"""Agent handlers used outside the chat session UI (discussion board replies)."""
from .models import AgentMessage, AgentSession
from .services import generate_reply, _citations, retrieve_sources


def agent_reply_for_thread(agent, thread, body, user):
    """Generate an agent answer to a discussion message in the context of the thread.

    Returns (text, citations). Uses the same orchestration path and session log as the AI office.
    """
    session = AgentSession.objects.create(
        user=user, agent=agent, course=thread.course,
        title=f"Discussion: {thread.title}"[:190],
        context={"thread_id": thread.id},
    )
    prompt = (
        f"Discussion thread on the {thread.course.code} board.\n"
        f"Title: {thread.title}\nCategory: {thread.get_category_display()}\n"
        f"Original question: {thread.body[:2000]}\n\n"
        f"Latest message: {body[:2000]}"
    )
    reply = generate_reply(session, prompt)
    return reply.content, reply.citations or []
