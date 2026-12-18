import logging, os
import bittensor as bt
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class DataSynapse:
    query: str = ""
    answer: str = ""

class Miner:
    def __init__(self):
        self.axon = bt.axon(wallet=None)
        self.endpoint = os.environ.get("MINER_ENDPOINT", "")
    async def forward(self, synapse: DataSynapse) -> DataSynapse:
        synapse.answer = "verified"
        return synapse
