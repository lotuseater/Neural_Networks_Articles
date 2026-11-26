import argparse, json, random, time
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

def run(seed, architecture, steps, hidden=96, nkeys=24, nvals=6,
        nfacts=6, batch=96, lr=.001):
    torch.manual_seed(seed)
    random.seed(seed)
    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.inp = nn.Linear(nkeys + nvals, hidden)
            self.rnn = (None if architecture == "mean" else
                        nn.LSTM(hidden, hidden, batch_first=True)
                        if architecture.startswith("lstm") else
                        nn.GRU(hidden, hidden, batch_first=True))
            self.q = nn.Linear(nkeys, hidden)
            if architecture.endswith("final") or architecture == "mean":
                self.out = nn.Sequential(nn.Linear(hidden * 2, hidden),
                                         nn.Tanh(), nn.Linear(hidden, nvals))
            else:
                self.out = nn.Linear(hidden, nvals)
        def forward(self, facts, query):
            x = torch.tanh(self.inp(facts))
            if self.rnn is None:
                h = x.mean(1)
                q = torch.tanh(self.q(query))
                return self.out(torch.cat([h, q], -1)), None
            states, state = self.rnn(x)
            q = torch.tanh(self.q(query))
            if architecture.endswith("final"):
                h = state[0][-1] if architecture.startswith("lstm") else state[-1]
                return self.out(torch.cat([h, q], -1)), None
            scores = (states * q[:, None, :]).sum(-1) / (hidden ** .5)
            weights = scores.softmax(-1)
            context = (states * weights[:, :, None]).sum(1)
            return self.out(context), weights
    model = Net()
    opt = torch.optim.AdamW(model.parameters(), lr=lr)
    def sample(bs):
        keys = torch.stack([torch.randperm(nkeys)[:nfacts] for _ in range(bs)])
        vals = torch.randint(nvals, (bs, nfacts))
        chosen = torch.randint(nfacts, (bs,))
        qkey = keys[torch.arange(bs), chosen]
        target = vals[torch.arange(bs), chosen]
        facts = torch.zeros(bs, nfacts, nkeys + nvals)
        facts.scatter_(2, keys.unsqueeze(-1), 1.)
        facts.scatter_(2, (nkeys + vals).unsqueeze(-1), 1.)
        return facts, F.one_hot(qkey, nkeys).float(), target, chosen
    start = time.time()
    for _ in range(steps):
        facts, query, target, _ = sample(batch)
        logits, _ = model(facts, query)
        loss = F.cross_entropy(logits, target)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
    model.eval()
    accuracies, slot_accuracies = [], []
    with torch.no_grad():
        for _ in range(20):
            facts, query, target, chosen = sample(512)
            logits, weights = model(facts, query)
            accuracies.append((logits.argmax(-1) == target).float().mean().item())
            if weights is not None:
                slot_accuracies.append((weights.argmax(-1) == chosen).float().mean().item())
    return {"seed":seed, "architecture":architecture, "steps":steps,
            "accuracy":float(np.mean(accuracies)),
            "slot_selection_accuracy":float(np.mean(slot_accuracies)) if slot_accuracies else None,
            "seconds":time.time()-start}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--seeds",type=int,nargs="+",default=[11,22,33])
    args=parser.parse_args()
    specs=[("lstm-final",1000,.001),("gru-final",1000,.001),("mean",1000,.001),
           ("gru-attention",1200,.001),("lstm-attention",3500,.002)]
    results=[]
    for arch,steps,lr in specs:
        for seed in args.seeds:
            r=run(seed,arch,steps,lr=lr)
            results.append(r); print(json.dumps(r),flush=True)
    print("SUMMARY",json.dumps(results),flush=True)
if __name__=="__main__": main()
