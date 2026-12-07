from os import getenv
from typing import Any, Dict, List, Optional

import httpx

from agno.tools import Toolkit
from agno.utils.log import log_debug, log_error

BASE_URL = "https://socialtap.dev/v1"


class SocialTapTools(Toolkit):
    """Public social media data from the SocialTap API (https://socialtap.dev).

    One API key reads profiles, posts, comments, transcripts and search results from TikTok,
    Instagram, YouTube, X, Reddit, LinkedIn, Facebook, Threads and other platforms, in the
    same JSON shape on every platform. Requests go through ``httpx``, already an Agno
    dependency.

    Args:
        api_key (Optional[str]): SocialTap API key. Falls back to the SOCIALTAP_API_KEY env variable.
        enable_get_profile (bool): Enable get_profile. Default is True.
        enable_list_posts (bool): Enable list_posts. Default is True.
        enable_get_post (bool): Enable get_post. Default is True.
        enable_list_comments (bool): Enable list_comments. Default is True.
        enable_get_transcript (bool): Enable get_transcript. Default is True.
        enable_search_platform_posts (bool): Enable search_platform_posts. Default is True.
        all (bool): Enable all tools. Overrides individual flags when True. Default is False.
        timeout (int): Timeout in seconds for each API request. Default is 60.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        enable_get_profile: bool = True,
        enable_list_posts: bool = True,
        enable_get_post: bool = True,
        enable_list_comments: bool = True,
        enable_get_transcript: bool = True,
        enable_search_platform_posts: bool = True,
        all: bool = False,
        timeout: int = 60,
        **kwargs,
    ):
        self.api_key: Optional[str] = api_key or getenv("SOCIALTAP_API_KEY")
        if not self.api_key:
            log_error("SOCIALTAP_API_KEY not set. Please set the SOCIALTAP_API_KEY environment variable.")

        tools: List[Any] = []
        if all or enable_get_profile:
            tools.append(self.get_profile)
        if all or enable_list_posts:
            tools.append(self.list_posts)
        if all or enable_get_post:
            tools.append(self.get_post)
        if all or enable_list_comments:
            tools.append(self.list_comments)
        if all or enable_get_transcript:
            tools.append(self.get_transcript)
        if all or enable_search_platform_posts:
            tools.append(self.search_platform_posts)

        super().__init__(name="socialtap_tools", tools=tools, timeout=timeout, **kwargs)

    def _get(self, platform: str, endpoint: str, params: Dict[str, Optional[str]]) -> str:
        """Call GET /v1/{platform}/{endpoint} and return the JSON body, or an error message the agent can act on."""
        if not self.api_key:
            return "Error: SOCIALTAP_API_KEY not set"

        platform = platform.strip().lower()
        if not platform.isalpha():
            return f"Error: unknown platform {platform!r}"

        url = f"{BASE_URL}/{platform}/{endpoint}"
        log_debug(f"SocialTap request: {url}")
        try:
            response = httpx.get(
                url,
                params={k: v for k, v in params.items() if v is not None},
                headers={"x-api-key": self.api_key},
                timeout=self.timeout,
            )
        except httpx.HTTPError as e:
            log_error(f"SocialTap request failed: {e}")
            return f"Error calling SocialTap: {e}"

        if response.is_success:
            return response.text

        try:
            error = response.json()["error"]
            message = f"{error['code']}: {error['message']}"
        except (ValueError, KeyError, TypeError):
            message = response.text
        log_error(f"SocialTap error {response.status_code}: {message}")
        return f"Error from SocialTap ({response.status_code}): {message}"

    def get_profile(self, platform: str, handle: str) -> str:
        """Use this function to get a public profile on a social media platform.

        Args:
            platform (str): Platform ID, e.g. tiktok, instagram, youtube, x, reddit, linkedin, facebook or threads.
            handle (str): The username (with or without @) or a link to the profile.

        Returns:
            str: JSON with the profile under "data": name, bio, follower and post counts, links.
        """
        return self._get(platform, "profile", {"handle": handle})

    def list_posts(self, platform: str, handle: str, cursor: Optional[str] = None) -> str:
        """Use this function to list a profile's recent public posts, newest first.

        Args:
            platform (str): Platform ID, e.g. tiktok, instagram, youtube, x, reddit, linkedin, facebook or threads.
            handle (str): The username (with or without @) or a link to the profile.
            cursor (Optional[str]): page.next_cursor from a previous result, to get the next page.

        Returns:
            str: JSON with a page of posts under "data" and the next cursor under "page".
        """
        return self._get(platform, "posts", {"handle": handle, "cursor": cursor})

    def get_post(self, platform: str, url: str) -> str:
        """Use this function to get a public post or video from its link.

        Args:
            platform (str): Platform ID, e.g. tiktok, instagram, youtube, x, reddit, linkedin, facebook or threads.
            url (str): Link to the post, as shared.

        Returns:
            str: JSON with the post under "data": text, author, media, view, like and comment counts.
        """
        return self._get(platform, "post", {"url": url})

    def list_comments(self, platform: str, url: str, cursor: Optional[str] = None) -> str:
        """Use this function to list the public comments on a post or video.

        Args:
            platform (str): Platform ID, e.g. tiktok, instagram, youtube, x, reddit, linkedin, facebook or threads.
            url (str): Link to the post, as shared.
            cursor (Optional[str]): page.next_cursor from a previous result, to get the next page.

        Returns:
            str: JSON with a page of comments under "data" and the next cursor under "page".
        """
        return self._get(platform, "comments", {"url": url, "cursor": cursor})

    def get_transcript(self, platform: str, url: str, lang: Optional[str] = None) -> str:
        """Use this function to get the transcript of a video from its link.

        Uses the video's captions. Short videos without captions are transcribed from their audio.

        Args:
            platform (str): Platform ID, e.g. youtube, tiktok, instagram, x, reddit, linkedin or facebook.
            url (str): Link to the video, as shared.
            lang (Optional[str]): Preferred caption language as a BCP-47 tag, e.g. en or pt-BR.

        Returns:
            str: JSON with the transcript under "data": the full text and timed segments.
        """
        return self._get(platform, "transcript", {"url": url, "lang": lang})

    def search_platform_posts(self, platform: str, query: str, cursor: Optional[str] = None) -> str:
        """Use this function to search a platform's public posts by keyword.

        Args:
            platform (str): Platform ID, e.g. tiktok, instagram, youtube, x, reddit, linkedin, facebook or threads.
            query (str): Words to search for.
            cursor (Optional[str]): page.next_cursor from a previous result, to get the next page.

        Returns:
            str: JSON with a page of matching posts under "data" and the next cursor under "page".
        """
        return self._get(platform, "search_posts", {"query": query, "cursor": cursor})
