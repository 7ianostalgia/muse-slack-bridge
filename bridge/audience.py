"""Audience resolution: the access gate, applied at the listener.

An event either resolves to exactly one configured audience or is dropped
silently. Bodies of dropped events are never retained by callers.
"""
from __future__ import annotations

from dataclasses import dataclass

from .config import Audience, BridgeConfig

_IGNORED_SUBTYPES = {
    "message_changed", "message_deleted", "message_replied",
    "channel_join", "channel_leave", "group_join", "group_leave",
}


@dataclass
class Decision:
    accepted: bool
    reason: str
    audience: Audience | None = None
    user: str | None = None


def mentions_bot(text, bot_user_id: str) -> bool:
    return isinstance(text, str) and f"<@{bot_user_id}>" in text


def resolve_event(cfg: BridgeConfig, event: dict, bot_user_id: str) -> Decision:
    if event.get("subtype") in _IGNORED_SUBTYPES:
        return Decision(False, "system-event")
    if event.get("type") not in ("message", "app_mention"):
        return Decision(False, "unsupported-type")

    channel = event.get("channel", "")
    user = event.get("user")
    bot_id = event.get("bot_id")
    if isinstance(bot_id, str):
        # Some Slack bot_message events carry a B ID without a U ID.
        # Resolve only a mapping configured for an agent in this room.
        for candidate in cfg.audiences:
            agent = candidate.agent_bot_users.get(bot_id)
            if agent in candidate.agent_channels.get(channel, set()):
                if user and user != agent:
                    return Decision(False, "bot-user-mismatch")
                user = agent
                break
    if not user or user == bot_user_id:
        return Decision(False, "no-user")
    audience = cfg.audience_for_sender(user, channel)
    if audience is None:
        return Decision(False, "no-audience")

    agents = audience.agent_channels.get(channel, set())
    if ((bot_id or event.get("bot_profile") or event.get("subtype") == "bot_message")
            and user not in agents):
        return Decision(False, "unapproved-bot")
    channel_type = event.get("channel_type") or (
        "im" if channel.startswith("D") else "channel"
    )
    if channel_type == "mpim":
        return Decision(False, "group-dm-disabled")
    if channel_type == "im":
        if user not in audience.user_ids:
            return Decision(False, "agent-dm-disabled")
        if not audience.dm_enabled:
            return Decision(False, "dm-disabled")
        return Decision(True, "dm", audience, user)

    if channel not in audience.channel_allowlist:
        return Decision(False, "channel-not-allowlisted")
    requires_mention = (audience.agent_room_requires_mention(user) if agents else
                        audience.mentions_only_in_channels and event.get("type") == "message")
    if requires_mention and not mentions_bot(event.get("text"), bot_user_id):
        return Decision(False, "no-mention")
    return Decision(True, "channel", audience, user)
