"""AgentsView read-only client (Part 124).

AgentsView is a conversation hub; PeerForge consumes it, it does not own it.
The client takes an injected query function, so there is no SQL here and no
write path: a call can read conversations, a conversation, or a search result,
and nothing else.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence

MAX_LIMIT = 200


@dataclass
class Conversation:
    id: str
    title: str = ""
    agent: str = ""
    updated_at: str = ""
    messages: int = 0

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Conversation":
        return cls(id=str(row.get("id", "")), title=str(row.get("title", "")),
                   agent=str(row.get("agent", "")),
                   updated_at=str(row.get("updated_at", "")),
                   messages=int(row.get("messages", 0)))

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "title": self.title, "agent": self.agent,
                "updated_at": self.updated_at, "messages": self.messages}


class ConversationClient:
    def __init__(self, query: Callable[[str, Sequence[Any]], List[Dict[str, Any]]]):
        if not callable(query):
            raise TypeError("query must be callable")
        self._query = query

    @staticmethod
    def _limit(limit: int) -> int:
        return max(1, min(int(limit), MAX_LIMIT))

    def conversations(self, *, limit: int = 50,
                      agent: Optional[str] = None) -> List[Dict[str, Any]]:
        if agent:
            rows = self._query(
                "SELECT id, title, agent, updated_at, messages FROM conversations "
                "WHERE agent = ? ORDER BY updated_at DESC LIMIT ?",
                [agent, self._limit(limit)])
        else:
            rows = self._query(
                "SELECT id, title, agent, updated_at, messages FROM conversations "
                "ORDER BY updated_at DESC LIMIT ?", [self._limit(limit)])
        return [Conversation.from_row(row).as_dict() for row in rows]

    def conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        rows = self._query(
            "SELECT id, title, agent, updated_at, messages FROM conversations "
            "WHERE id = ? LIMIT 1", [str(conversation_id)])
        return Conversation.from_row(rows[0]).as_dict() if rows else None

    def search(self, term: str, *, limit: int = 20) -> List[Dict[str, Any]]:
        if not str(term).strip():
            raise ValueError("search term is required")
        rows = self._query(
            "SELECT id, title, agent, updated_at, messages FROM conversations "
            "WHERE title LIKE ? ORDER BY updated_at DESC LIMIT ?",
            ["%" + str(term) + "%", self._limit(limit)])
        return [Conversation.from_row(row).as_dict() for row in rows]