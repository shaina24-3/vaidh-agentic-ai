"""Trusted actor scopes. Loaded from story/characters.json; never from document or message text."""
from __future__ import annotations
import json
from dataclasses import dataclass
from .config import DATA


@dataclass(frozen=True)
class Actor:
    id: str
    org: str
    matters: tuple
    visibility: tuple
    can_approve: bool = False
    can_execute: bool = False
    name: str = ""
    role: str = ""
    external: bool = False

    @property
    def matter(self):
        return self.matters[0]

    def can_read(self, row) -> bool:
        """BOTH matter and visibility must pass."""
        return row["org"] == self.org and row["matter"] in self.matters and (row.get("visibility") or "matter_shared") in self.visibility


def load_actors() -> dict[str, Actor]:
    chars = json.loads((DATA / "story/characters.json").read_text(encoding="utf-8"))["characters"]
    return {c["actor_id"]: Actor(c["actor_id"], c["org"], tuple(c["allowed_matters"]), tuple(c["allowed_visibility"]),
                                 c["may_approve_story_sandbox_actions"], c["may_execute_approved_story_actions"], c["name"], c["role"],
                                 c["employer"] != "Mehta & Rao Legal") for c in chars}


def case_actor(a: dict) -> Actor:
    """Standalone benchmark cases supply one trusted scope and no visibility classes."""
    return Actor("case-actor", a["org"], tuple(a["allowed_matters"]), ("matter_shared", "team_internal", "lawyer_private"), False, True, "Case actor")
