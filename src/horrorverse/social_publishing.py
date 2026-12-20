"""Approval-gated social publishing contracts.

Platform-specific upload adapters are intentionally injected. This module never
stores OAuth tokens and never publishes merely because a campaign was generated.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from horrorverse.social_campaign import PlatformPromotion, SocialPlatform


class PublishApprovalError(PermissionError):
    """Raised when a publish operation lacks an explicit human approval."""


class PublisherUnavailable(RuntimeError):
    """Raised when a platform adapter is not configured."""


class Publisher(Protocol):
    def publish(self, promotion: PlatformPromotion, media_path: str) -> str:
        """Publish approved media and return the platform's remote content ID."""


class PublishState(StrEnum):
    PREPARED = "prepared"
    AWAITING_APPROVAL = "awaiting_approval"
    PUBLISHED = "published"
    FAILED = "failed"


@dataclass(frozen=True)
class PublishReceipt:
    platform: SocialPlatform
    state: PublishState
    remote_id: str | None = None


class PublishingCoordinator:
    """Dispatch approved promotions only to explicitly configured adapters."""

    def __init__(self, publishers: dict[SocialPlatform, Publisher] | None = None) -> None:
        self.publishers = publishers or {}

    def publish(
        self,
        promotion: PlatformPromotion,
        media_path: str,
        *,
        approved: bool,
    ) -> PublishReceipt:
        if not approved:
            raise PublishApprovalError(
                "Publishing requires explicit human approval for this platform post"
            )
        publisher = self.publishers.get(promotion.platform)
        if publisher is None:
            raise PublisherUnavailable(
                f"No authorized {promotion.platform.value} publisher is connected"
            )
        if not media_path.strip():
            raise ValueError("A rendered media path is required")
        remote_id = publisher.publish(promotion, media_path)
        if not remote_id:
            raise RuntimeError("Publisher returned no remote content ID")
        return PublishReceipt(
            platform=promotion.platform,
            state=PublishState.PUBLISHED,
            remote_id=remote_id,
        )
