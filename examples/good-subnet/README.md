# ExampleSubnet — verified data commodity
## Problem and market
Buyers need verified data; miners supply it, validators score it.
## Quickstart / install
pip install -r requirements.txt  # example demo below
## Miner
Run: python -m miner.miner --netuid 999  (testnet first, finney for mainnet)
## Validator
Run: python -m validator.validator --netuid 999
## Incentive mechanism
Scoring rewards accuracy against held-out ground truth; duplicate and
sybil submissions are penalised; weights are normalised each epoch.
