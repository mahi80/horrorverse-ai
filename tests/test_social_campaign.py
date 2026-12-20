from copy import deepcopy

import pytest

from horrorverse.story import StoryPackage
from horrorverse.social_campaign import SocialCampaign, SocialPlatform, build_social_campaign
from test_story import _valid_package


def _suspense_story():
    payload = _valid_package()
    payload["scenes"].append({
        "scene_number": 2,
        "heading": "INT. SIGNAL ROOM - NIGHT",
        "purpose": "A clue appears in the old records.",
        "narration": "लॉगबुक में रवि की लिखावट आज की तारीख से पहले मिलती है।",
        "dialogue": ["यह लिखावट मेरी है, लेकिन मैंने यह पन्ना कभी नहीं लिखा।"],
        "visual_prompt": "धूल भरा रेलवे सिग्नल रूम और पुरानी लॉगबुक।",
        "duration_seconds": 60,
        "sound_notes": "धीमी घड़ी की टिक-टिक",
        "characters": ["Ravi"],
    })
    payload["narrative_quality"] = {
        "realism": {
            "setting_detail": "एक छोटे शहर का पुराना रेलवे स्टेशन और उसका रात का ड्यूटी रूम।",
            "everyday_behaviours": ["गार्ड हर घंटे लॉगबुक में एंट्री करता है।"],
            "human_motives": ["रवि अपनी नौकरी बचाना चाहता है।"],
            "supernatural_rules": ["आवाज़ केवल बंद प्लेटफॉर्म पर सुनाई देती है।"],
            "evidence_and_ambiguity": ["लॉगबुक की लिखावट रवि जैसी है, पर तारीख पुरानी है।"],
            "cultural_grounding": "स्थानीय बोलचाल और रेलवे ड्यूटी की सामान्य दिनचर्या।",
        },
        "suspense_beats": [{
            "scene_number": 1,
            "viewer_question": "बंद स्टेशन पर ट्रेन की आवाज़ कौन कर रहा है?",
            "planted_clue": "लॉगबुक में रवि के हस्ताक्षर पहले से मौजूद हैं।",
            "escalation": "उसी समय बंद सिग्नल अपने आप हरा हो जाता है।",
            "payoff_scene": 2,
            "payoff": "रवि को अपनी ही लिखावट में अगली रात की ड्यूटी मिलती है।",
            "reveal_strength": 3,
        }],
    }
    return StoryPackage.model_validate(payload)


def test_realism_and_suspense_map_validate_scene_references():
    story = _suspense_story()
    assert story.narrative_quality.suspense_beats[0].payoff_scene == 2
    payload = story.model_dump()
    payload["narrative_quality"]["suspense_beats"][0]["payoff_scene"] = 99
    with pytest.raises(ValueError, match="unknown scene"):
        StoryPackage.model_validate(payload)


def test_suspense_beat_rejects_payoff_before_setup():
    payload = _suspense_story().model_dump()
    payload["narrative_quality"]["suspense_beats"][0]["payoff_scene"] = 1
    with pytest.raises(ValueError, match="after its setup"):
        StoryPackage.model_validate(payload)


def test_campaign_links_facebook_and_shorts_to_same_full_episode():
    story = _suspense_story()
    url = "https://www.youtube.com/watch?v=abc123"
    campaign = build_social_campaign(story, url)
    assert campaign.canonical_episode_url == url
    assert {item.platform for item in campaign.promotions} == set(SocialPlatform)
    for item in campaign.promotions:
        assert len(item.teaser_shots) == 5
        if item.platform == SocialPlatform.INSTAGRAM_REELS:
            assert item.destination_url is None
            assert "bio" in item.call_to_action.lower()
        else:
            assert item.destination_url == url
    assert campaign.promotions[1].destination_url == campaign.promotions[0].destination_url


def test_campaign_rejects_non_youtube_destination():
    with pytest.raises(ValueError, match="YouTube video URL"):
        build_social_campaign(_suspense_story(), "https://example.com/video")



def test_publishing_requires_explicit_approval_and_connected_adapter():
    from horrorverse.social_publishing import (
        PublishApprovalError,
        PublisherUnavailable,
        PublishingCoordinator,
    )

    promotion = build_social_campaign(
        _suspense_story(), "https://youtu.be/abc123"
    ).promotions[0]
    coordinator = PublishingCoordinator()
    with pytest.raises(PublishApprovalError):
        coordinator.publish(promotion, "episode.mp4", approved=False)
    with pytest.raises(PublisherUnavailable):
        coordinator.publish(promotion, "episode.mp4", approved=True)


def test_publishing_dispatches_only_after_approval():
    from horrorverse.social_publishing import PublishState, PublishingCoordinator

    class FakePublisher:
        def publish(self, promotion, media_path):
            assert media_path == "teaser.mp4"
            return "remote-123"

    promotion = build_social_campaign(
        _suspense_story(), "https://youtu.be/abc123"
    ).promotions[0]
    coordinator = PublishingCoordinator({promotion.platform: FakePublisher()})
    receipt = coordinator.publish(promotion, "teaser.mp4", approved=True)
    assert receipt.state == PublishState.PUBLISHED
    assert receipt.remote_id == "remote-123"



def test_social_campaign_preview_api_returns_all_platforms():
    from fastapi.testclient import TestClient

    from horrorverse.api import app

    story = _suspense_story()
    response = TestClient(app).post(
        "/api/v1/social-campaign/preview",
        json={
            "story_package": story.model_dump(mode="json"),
            "canonical_episode_url": "https://www.youtube.com/watch?v=abc123",
        },
    )
    assert response.status_code == 200
    campaign = response.json()
    assert len(campaign["promotions"]) == 3
    assert campaign["canonical_episode_url"] == "https://www.youtube.com/watch?v=abc123"
