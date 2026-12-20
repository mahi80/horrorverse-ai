"""Cross-platform teaser and click-through campaign derived from one approved story."""
from __future__ import annotations

from enum import StrEnum
from urllib.parse import urlparse

from pydantic import BaseModel, Field, model_validator

from horrorverse.story import StoryPackage


class SocialPlatform(StrEnum):
    YOUTUBE_SHORTS = "youtube_shorts"
    FACEBOOK_REELS = "facebook_reels"
    INSTAGRAM_REELS = "instagram_reels"


class TeaserShot(BaseModel):
    start_seconds: int = Field(ge=0, le=60)
    duration_seconds: int = Field(ge=1, le=15)
    visual_direction: str = Field(min_length=5, max_length=500)
    voiceover: str = Field(min_length=1, max_length=700)
    on_screen_text: str = Field(min_length=1, max_length=120)


class PlatformPromotion(BaseModel):
    platform: SocialPlatform
    aspect_ratio: str = "9:16"
    target_duration_seconds: int = Field(default=30, ge=15, le=60)
    title: str = Field(min_length=1, max_length=100)
    caption: str = Field(min_length=1, max_length=2200)
    call_to_action: str = Field(min_length=1, max_length=300)
    destination_url: str | None = None
    destination_note: str = ""
    hashtags: list[str] = Field(default_factory=list, max_length=15)
    teaser_shots: list[TeaserShot] = Field(min_length=2, max_length=8)


class SocialCampaign(BaseModel):
    canonical_episode_url: str
    episode_title: str
    thumbnail_text: str = Field(min_length=1, max_length=60)
    pinned_comment: str = Field(min_length=1, max_length=500)
    promotions: list[PlatformPromotion] = Field(min_length=3, max_length=3)
    fictional_content_disclosure: str = "काल्पनिक हॉरर कहानी | Fictional horror story"

    @model_validator(mode="after")
    def validate_destinations(self) -> SocialCampaign:
        parsed = urlparse(self.canonical_episode_url)
        if parsed.scheme != "https" or parsed.netloc not in {
            "youtube.com", "www.youtube.com", "youtu.be", "m.youtube.com"
        }:
            raise ValueError("Canonical destination must be an HTTPS YouTube video URL")
        expected = set(SocialPlatform)
        actual = {item.platform for item in self.promotions}
        if actual != expected:
            raise ValueError("Campaign must include Shorts, Facebook Reels and Instagram Reels")
        for promotion in self.promotions:
            if promotion.platform == SocialPlatform.INSTAGRAM_REELS:
                if promotion.destination_url is not None:
                    raise ValueError("Instagram caption must not imply a clickable caption URL")
            elif promotion.destination_url != self.canonical_episode_url:
                raise ValueError("Every clickable promotion must link to the canonical episode")
        return self


def build_social_campaign(
    story: StoryPackage,
    canonical_episode_url: str,
    *,
    hashtags: list[str] | None = None,
) -> SocialCampaign:
    """Create platform-aware teaser scripts that all lead to the same full episode."""
    clue = (
        story.narrative_quality.suspense_beats[0]
        if story.narrative_quality.suspense_beats
        else None
    )
    opening = story.opening_hook.strip()
    setup = story.scenes[0].narration.strip()
    middle = story.scenes[1].narration.strip() if len(story.scenes) > 1 else story.climax.strip()
    cliffhanger = (
        clue.viewer_question
        if clue is not None
        else "लेकिन उस रात जो हुआ, उसका जवाब अभी बाकी है…"
    )
    safe_tags = hashtags or ["#HorrorStory", "#HindiHorror", "#PsychologicalHorror"]
    safe_tags = [tag if tag.startswith("#") else f"#{tag}" for tag in safe_tags[:12]]

    shots = [
        TeaserShot(
            start_seconds=0,
            duration_seconds=5,
            visual_direction="Start with the most unsettling ordinary detail; no logo intro.",
            voiceover=opening,
            on_screen_text="एक बात समझ नहीं आई…",
        ),
        TeaserShot(
            start_seconds=5,
            duration_seconds=9,
            visual_direction="Ground the scene in a recognisable place; slow restrained push-in.",
            voiceover=setup,
            on_screen_text="सब कुछ सामान्य लग रहा था।",
        ),
        TeaserShot(
            start_seconds=14,
            duration_seconds=8,
            visual_direction="Show a clue, not the creature or the final reveal; hold the frame.",
            voiceover=middle,
            on_screen_text="फिर एक छोटी-सी बात बदल गई।",
        ),
        TeaserShot(
            start_seconds=22,
            duration_seconds=5,
            visual_direction="Cut before the answer; leave a quiet visual question.",
            voiceover=cliffhanger,
            on_screen_text="आख़िर वहाँ था कौन?",
        ),
        TeaserShot(
            start_seconds=27,
            duration_seconds=3,
            visual_direction="Clear end card with episode title and one readable CTA.",
            voiceover="पूरी कहानी अभी YouTube पर देखें।",
            on_screen_text="पूरी कहानी YouTube पर",
        ),
    ]

    title = f"{story.title} | एक ऐसी रात जिसे भूल नहीं पाएँगे"
    fb_caption = (
        f"{opening}\n\n{cliffhanger}\n\n"
        f"पूरी कहानी यहाँ देखें: {canonical_episode_url}\n"
        "यह एक काल्पनिक हॉरर कहानी है।\n\n" + " ".join(safe_tags)
    )
    ig_caption = (
        f"{opening}\n\n{cliffhanger}\n\n"
        "पूरी कहानी देखने के लिए bio में दिए गए YouTube link पर जाएँ। "
        "अभी इस Reel को save करें और किसी ऐसे दोस्त को भेजें जिसे रात में "
        "अकेले horror देखना पसंद है।\n"
        "यह एक काल्पनिक हॉरर कहानी है।\n\n" + " ".join(safe_tags)
    )
    shorts_caption = (
        f"{opening}\n\nपूरी कहानी: {canonical_episode_url}\n"
        "यह एक काल्पनिक हॉरर कहानी है।\n\n" + " ".join(safe_tags)
    )
    promotions = [
        PlatformPromotion(
            platform=SocialPlatform.YOUTUBE_SHORTS,
            title=title[:100],
            caption=shorts_caption,
            call_to_action="Watch the full episode on this YouTube channel.",
            destination_url=canonical_episode_url,
            destination_note="Use the canonical full-episode URL in description and pinned comment.",
            hashtags=safe_tags,
            teaser_shots=shots,
        ),
        PlatformPromotion(
            platform=SocialPlatform.FACEBOOK_REELS,
            title=title[:100],
            caption=fb_caption,
            call_to_action="Watch the complete episode on YouTube.",
            destination_url=canonical_episode_url,
            destination_note="Clickable YouTube URL in the Reel caption and first comment.",
            hashtags=safe_tags,
            teaser_shots=shots,
        ),
        PlatformPromotion(
            platform=SocialPlatform.INSTAGRAM_REELS,
            title=title[:100],
            caption=ig_caption,
            call_to_action="Open the YouTube link in bio for the full episode.",
            destination_url=None,
            destination_note="Instagram Reel captions are not treated as clickable links; place the same episode URL in the profile bio link.",
            hashtags=safe_tags,
            teaser_shots=shots,
        ),
    ]
    return SocialCampaign(
        canonical_episode_url=canonical_episode_url,
        episode_title=story.title,
        thumbnail_text="उस दरवाज़े के पीछे कौन था?",
        pinned_comment=f"पूरी कहानी यहाँ देखें: {canonical_episode_url}",
        promotions=promotions,
    )
