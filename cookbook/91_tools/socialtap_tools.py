"""
This is an example of how to use the SocialTapTools.

Prerequisites:
- Get a SocialTap API key at https://socialtap.dev/signup/?ref=oss-agno
- Set the API key as an environment variable:
    export SOCIALTAP_API_KEY=<your-api-key>
"""

from agno.agent import Agent
from agno.tools.socialtap import SocialTapTools

# ---------------------------------------------------------------------------
# Create Agent
# ---------------------------------------------------------------------------


agent = Agent(
    tools=[SocialTapTools()],
    markdown=True,
)

# ---------------------------------------------------------------------------
# Run Agent
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Should use get_transcript
    agent.print_response(
        "Summarize this video in five bullet points: https://www.youtube.com/watch?v=jNQXAC9IVRw"
    )

    # Should use get_profile and list_posts
    agent.print_response(
        "How many followers does @nasa have on TikTok, and what did they post most recently?"
    )

    # Should use search_platform_posts
    agent.print_response(
        "What are people on Reddit saying about Agno? Search for posts."
    )
