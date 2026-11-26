"""Experimental LSTM and curiosity modules for frozen Qwen wrappers.

These are research prototypes, not wired into Qwen internals. See the paired
experiment protocol before interpreting any performance claim.
"""
from dataclasses import dataclass
from typing import Optional
import torch
from torch import nn
import torch.nn.functional as F

@dataclass
class RecurrentState:
    h: torch.Tensor
    c: torch.Tensor

class LSTMHiddenBridge(nn.Module):
    """Insert between lower/upper Transformer blocks: [B,S,D] -> [B,S,D]."""
    def __init__(self, d_model: int, memory_dim: int = 128, dropout: float = 0.0):
        super().__init__()
        self.norm = nn.LayerNorm(d_model)
        self.in_proj = nn.Linear(d_model, memory_dim)
        self.lstm = nn.LSTM(memory_dim, memory_dim, batch_first=True)
        self.out_proj = nn.Linear(memory_dim, d_model)
        self.gate = nn.Linear(2*d_model, d_model)
        self.dropout = nn.Dropout(dropout)
        nn.init.normal_(self.out_proj.weight, mean=0.0, std=0.01)
        nn.init.zeros_(self.out_proj.bias)
        nn.init.zeros_(self.gate.weight)
        nn.init.constant_(self.gate.bias, -3.0)

    def initial_state(self, batch, device=None, dtype=None):
        p=next(self.parameters()); device=device or p.device; dtype=dtype or p.dtype
        z=torch.zeros(1,batch,self.lstm.hidden_size,device=device,dtype=dtype)
        return RecurrentState(z,z.clone())

    def forward(self, x, state: Optional[RecurrentState]=None, reset_mask=None):
        if x.ndim != 3: raise ValueError("x must be [B,S,D]")
        if state is None: state=self.initial_state(x.shape[0],x.device,x.dtype)
        if state.h.shape[1] != x.shape[0]: raise ValueError("state batch mismatch")
        if reset_mask is not None:
            keep=(~reset_mask.bool()).to(x.dtype).view(1,-1,1)
            state=RecurrentState(state.h*keep,state.c*keep)
        z,(h,c)=self.lstm(self.in_proj(self.norm(x)),(state.h,state.c))
        r=self.out_proj(self.dropout(z))
        gate=torch.sigmoid(self.gate(torch.cat([x,r],dim=-1)))
        return x+gate*r, RecurrentState(h,c)

class LSTMSoftPrefix(nn.Module):
    """Compress each segment to M continuous prefix vectors for next Qwen chunk."""
    def __init__(self,d_model,memory_dim=128,n_memory_tokens=4):
        super().__init__(); self.n_memory_tokens=n_memory_tokens
        self.lstm=nn.LSTM(d_model,memory_dim,batch_first=True)
        self.to_prefix=nn.Linear(2*memory_dim,n_memory_tokens*d_model)
        self.norm=nn.LayerNorm(d_model)

    def initial_state(self,batch,device=None,dtype=None):
        p=next(self.parameters()); device=device or p.device; dtype=dtype or p.dtype
        z=torch.zeros(1,batch,self.lstm.hidden_size,device=device,dtype=dtype)
        return RecurrentState(z,z.clone())

    def forward(self,segment,state: Optional[RecurrentState]=None):
        if segment.ndim != 3: raise ValueError("segment must be [B,S,D]")
        if state is None: state=self.initial_state(segment.shape[0],segment.device,segment.dtype)
        _,(h,c)=self.lstm(segment,(state.h,state.c))
        summary=torch.cat([h[-1],c[-1]],dim=-1)
        prefix=self.to_prefix(summary).view(segment.shape[0],self.n_memory_tokens,segment.shape[-1])
        return self.norm(prefix),RecurrentState(h,c)

class CuriosityScore(nn.Module):
    """Scores token/span priority from novelty, uncertainty, progress, relevance."""
    MODES=("novelty","uncertainty","info_gap","progress","balanced","learned")
    def __init__(self,mode="balanced",hidden=32):
        super().__init__()
        if mode not in self.MODES: raise ValueError(mode)
        self.mode=mode
        self.net=nn.Sequential(nn.Linear(4,hidden),nn.Tanh(),nn.Linear(hidden,1))
        nn.init.normal_(self.net[-1].weight, mean=0.0, std=0.01); nn.init.zeros_(self.net[-1].bias)

    def forward(self,novelty,uncertainty,learning_progress,relevance):
        f=torch.stack([novelty,uncertainty,learning_progress,relevance],dim=-1)
        if self.mode=="novelty": return novelty
        if self.mode=="uncertainty": return uncertainty
        if self.mode=="info_gap": return uncertainty*relevance
        if self.mode=="progress": return learning_progress*relevance
        if self.mode=="balanced":
            return relevance*(.35*novelty+.35*learning_progress+.30*uncertainty)
        return self.net(f).squeeze(-1)

class CuriosityAttentionBias(nn.Module):
    """Bounded additive curiosity prior on attention key logits; starts as identity."""
    def __init__(self,mode="balanced",max_bias=1.5,temperature=1.0):
        super().__init__(); self.score=CuriosityScore(mode)
        self.max_bias=max_bias; self.temperature=temperature
        self.gain=nn.Parameter(torch.tensor(0.0))

    def forward(self,logits,novelty,uncertainty,learning_progress,relevance,key_mask=None):
        raw=self.score(novelty,uncertainty,learning_progress,relevance)
        z=(raw-raw.mean(-1,keepdim=True))/(raw.std(-1,keepdim=True,unbiased=False)+1e-5)
        bias=self.max_bias*torch.tanh(z/self.temperature)*torch.tanh(self.gain)
        if key_mask is not None: bias=bias.masked_fill(~key_mask.bool(),0.)
        return logits+bias[:,None,None,:]

def multiscale_pool(x,spans=(1,4,16)):
    """Token/phrase/paragraph pooling on a token grid; semantic spans are external."""
    if x.ndim!=3: raise ValueError("x must be [B,S,D]")
    b,s,d=x.shape; out=[]
    for w in spans:
        if w<=1: out.append(x); continue
        pad=(-s)%w; y=F.pad(x.transpose(1,2),(0,pad)).transpose(1,2)
        p=y.reshape(b,-1,w,d).mean(2)
        out.append(p.repeat_interleave(w,dim=1)[:,:s])
    return out

def smoke():
    torch.manual_seed(20261126); torch.set_num_threads(4)
    b,s,d=8,24,64; x=torch.randn(b,s,d)
    bridge=LSTMHiddenBridge(d,32); y,st=bridge(x)
    assert y.shape==x.shape and st.h.shape==(1,b,32)
    _,s1=bridge(x[:,:12]); _,s2=bridge(x[:,12:],s1)
    _,sr=bridge(x[:,12:],s1,torch.ones(b,dtype=torch.bool))
    _,sz=bridge(x[:,12:])
    assert torch.allclose(sr.h,sz.h) and not torch.allclose(s2.h,sz.h)
    y.square().mean().backward(); assert bridge.in_proj.weight.grad is not None and bridge.in_proj.weight.grad.norm().item() > 0
    prefixer=LSTMSoftPrefix(d,16,4); p,ps=prefixer(x[:,:12]); p2,_=prefixer(x[:,12:],ps)
    assert p.shape==(b,4,d) and p2.shape==(b,4,d)
    logits=torch.randn(b,4,s,s); sig=[torch.rand(b,s) for _ in range(4)]
    for mode in CuriosityScore.MODES:
        m=CuriosityAttentionBias(mode); assert torch.equal(m(logits,*sig),logits)
        m.gain.data.fill_(.7); a=m(logits,*sig)
        assert a.shape==logits.shape and torch.isfinite(a).all()
        assert (a-logits).abs().max() <= 1.5001
    learned=CuriosityAttentionBias(mode='learned'); learned.gain.data.fill_(.2)
    probe=learned(logits,*sig); (probe*torch.randn_like(probe)).sum().backward()
    assert learned.score.net[-1].weight.grad is not None and learned.score.net[-1].weight.grad.norm().item()>0
    assert all(z.shape==x.shape for z in multiscale_pool(x))
    print("PASS: LSTM bridge/prefix, state reset, gradients, curiosity modes, bounded bias, multi-scale pooling")
if __name__=="__main__": smoke()
