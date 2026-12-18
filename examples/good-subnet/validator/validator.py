import logging, os
import bittensor as bt

logger = logging.getLogger(__name__)

def score(answer: str, ground_truth: str) -> float:
    return 1.0 if answer == ground_truth else 0.0

class Validator:
    def __init__(self):
        self.subtensor = bt.subtensor(network="test")
        self.metagraph = self.subtensor.metagraph(netuid=999)
        self.dendrite = bt.dendrite(wallet=None)
        self.health = True

    async def run_epoch(self):
        try:
            responses = await self.dendrite.query(timeout=12)
        except Exception:
            logger.exception("miner query failed; retry next epoch with backoff")
            return
        scores = [score(r, "verified") for r in responses]
        total = sum(scores) or 1
        weights = [s / total for s in scores]  # normalize before set_weights
        self.subtensor.set_weights(weights=weights)
