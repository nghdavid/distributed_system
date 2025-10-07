"""
Loss simulator for UDP packets.
Allows tunable drop probabilities for requests and responses.
"""

import random
from typing import Optional


class LossSimulator:
    """Simulates packet loss for testing."""

    def __init__(self, request_drop_prob: float = 0.0, response_drop_prob: float = 0.0, seed: Optional[int] = None):
        """
        Initialize loss simulator.

        Args:
            request_drop_prob: Probability (0.0-1.0) of dropping outgoing requests
            response_drop_prob: Probability (0.0-1.0) of dropping incoming responses
            seed: Random seed for reproducibility (None for random)
        """
        if not 0.0 <= request_drop_prob <= 1.0:
            raise ValueError(f"Invalid request_drop_prob: {request_drop_prob}")
        if not 0.0 <= response_drop_prob <= 1.0:
            raise ValueError(f"Invalid response_drop_prob: {response_drop_prob}")

        self.request_drop_prob = request_drop_prob
        self.response_drop_prob = response_drop_prob

        self.request_drops = 0
        self.response_drops = 0
        self.request_count = 0
        self.response_count = 0

        # Use separate random instance for reproducibility
        self.rng = random.Random(seed)

    def should_drop_request(self) -> bool:
        """
        Determine if an outgoing request should be dropped.

        Returns:
            True if packet should be dropped, False otherwise
        """
        self.request_count += 1
        if self.rng.random() < self.request_drop_prob:
            self.request_drops += 1
            return True
        return False

    def should_drop_response(self) -> bool:
        """
        Determine if an incoming response should be dropped.

        Returns:
            True if packet should be dropped, False otherwise
        """
        self.response_count += 1
        if self.rng.random() < self.response_drop_prob:
            self.response_drops += 1
            return True
        return False

    def get_stats(self) -> dict:
        """
        Get statistics about packet drops.

        Returns:
            Dict with counts and probabilities
        """
        return {
            'request_count': self.request_count,
            'request_drops': self.request_drops,
            'request_drop_rate': self.request_drops / self.request_count if self.request_count > 0 else 0.0,
            'response_count': self.response_count,
            'response_drops': self.response_drops,
            'response_drop_rate': self.response_drops / self.response_count if self.response_count > 0 else 0.0,
        }

    def reset_stats(self):
        """Reset drop statistics."""
        self.request_drops = 0
        self.response_drops = 0
        self.request_count = 0
        self.response_count = 0

    def __str__(self) -> str:
        stats = self.get_stats()
        return (
            f"LossSimulator(req_prob={self.request_drop_prob:.2f}, resp_prob={self.response_drop_prob:.2f}, "
            f"req_drops={stats['request_drops']}/{stats['request_count']}, "
            f"resp_drops={stats['response_drops']}/{stats['response_count']})"
        )


def parse_loss_config(loss_str: str) -> tuple:
    """
    Parse loss configuration string.

    Format: "req=0.1,resp=0.2" or "0.1,0.2"

    Returns:
        Tuple of (request_drop_prob, response_drop_prob)

    Raises:
        ValueError: If format is invalid
    """
    loss_str = loss_str.strip()

    if not loss_str or loss_str == "0" or loss_str == "0.0":
        return 0.0, 0.0

    # Try key=value format
    if '=' in loss_str:
        parts = {}
        for part in loss_str.split(','):
            part = part.strip()
            if '=' not in part:
                raise ValueError(f"Invalid loss format: '{part}'")
            key, value = part.split('=', 1)
            key = key.strip().lower()
            try:
                parts[key] = float(value.strip())
            except ValueError:
                raise ValueError(f"Invalid probability value: '{value}'")

        req_prob = parts.get('req', parts.get('request', 0.0))
        resp_prob = parts.get('resp', parts.get('response', 0.0))

        return req_prob, resp_prob

    # Try simple comma-separated format
    if ',' in loss_str:
        parts = loss_str.split(',')
        if len(parts) != 2:
            raise ValueError(f"Expected 2 values, got {len(parts)}")
        try:
            req_prob = float(parts[0].strip())
            resp_prob = float(parts[1].strip())
            return req_prob, resp_prob
        except ValueError:
            raise ValueError(f"Invalid probability values: '{loss_str}'")

    # Single value - apply to both
    try:
        prob = float(loss_str)
        return prob, prob
    except ValueError:
        raise ValueError(f"Invalid loss configuration: '{loss_str}'")
