"""Hand-designed ranking sanity check, not a learned-model benchmark."""
import torch
from lstm_curiosity_prototype import CuriosityScore

novelty=torch.tensor([[.60,1.00]])
uncertainty=torch.tensor([[.80,1.00]])
progress=torch.tensor([[.90,.10]])
relevance=torch.tensor([[1.00,.05]])
novel=CuriosityScore("novelty")(novelty,uncertainty,progress,relevance)
balanced=CuriosityScore("balanced")(novelty,uncertainty,progress,relevance)
assert novel.argmax(-1).item()==1
assert balanced.argmax(-1).item()==0
print({"status":"PASS","novelty_only":novel.tolist(),"balanced":balanced.tolist(),
       "scope":"constructed sanity case, not Qwen efficacy"})
