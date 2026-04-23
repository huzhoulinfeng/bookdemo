import json
from typing import Optional, Generator

import requests

from src.config import config
from src.vector_store import vector_store


class ChatManager:
    """Handles chat interactions with LLM and RAG."""

    SYSTEM_PROMPT = """你是一个高效的助手。请仅根据以下【参考资料】回答用户问题。
如果资料中没有答案，请直接说"资料中未提及"，不要编造。

【参考资料】
{references}

【用户问题】
{user_query}"""

    NO_CONTEXT_PROMPT = """你是一个有用的AI助手。请回答用户的问题。"""

    def __init__(self):
        self.api_key = config.openai_api_key
        self.base_url = config.openai_base_url.rstrip('/')
        self.model = config.openai_model

    def _make_request(self, messages: list, stream: bool = True):
        """Make chat completions request using requests."""
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "model": self.model,
            "messages": messages,
            "stream": stream
        }

        response = requests.post(url, headers=headers, json=data, stream=stream, timeout=120)
        response.raise_for_status()
        return response

    def _format_references(self, sources: list[dict]) -> str:
        """Format reference documents for the prompt."""
        if not sources:
            return "（无参考资料）"

        formatted = []
        for i, source in enumerate(sources, 1):
            content = source["content"][:500] + "..." if len(source["content"]) > 500 else source["content"]
            formatted.append(
                f"<doc_{i}> [{source['metadata'].get('resource_name', 'Unknown')}]\n{content}\n</doc_{i}>"
            )
        return "\n\n".join(formatted)

    def chat(
        self,
        message: str,
        resource_ids: Optional[list[str]] = None,
        stream: bool = True
    ) -> Generator[tuple[str, list[dict]], None, None]:
        """
        Send a chat message and get a response.
        Returns (response_text, sources).
        """
        sources = []

        # If resource_ids specified or we have checked resources, do RAG
        if resource_ids:
            search_results = vector_store.similarity_search(
                query=message,
                resource_ids=resource_ids,
                top_k=config.top_k
            )
            sources = search_results

        if sources:
            system_prompt = self.SYSTEM_PROMPT.format(
                references=self._format_references(sources),
                user_query=message
            )
        else:
            system_prompt = self.NO_CONTEXT_PROMPT

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": message}
        ]

        response = self._make_request(messages, stream=stream)

        if stream:
            full_response = ""
            for line in response.iter_lines():
                if not line:
                    continue
                line = line.decode('utf-8')
                if line.startswith('data: '):
                    data_str = line[6:]
                    if data_str == '[DONE]':
                        break
                    try:
                        data = json.loads(data_str)
                        delta = data.get('choices', [{}])[0].get('delta', {})
                        content = delta.get('content')
                        if content:
                            full_response += content
                            yield content, sources
                    except json.JSONDecodeError:
                        continue
        else:
            result = response.json()
            full_response = result['choices'][0]['message']['content']
            yield full_response, sources

    def chat_stream(
        self,
        message: str,
        resource_ids: Optional[list[str]] = None
    ) -> Generator[tuple[str, list[dict]], None, None]:
        """Stream chat response with sources."""
        yield from self.chat(message, resource_ids, stream=True)


chat_manager = ChatManager()
