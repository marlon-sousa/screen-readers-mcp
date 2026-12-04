---
order: 5
description: How the agent and the person at the computer talk — announcements, questions, the person writing to the agent first, and the agent layer and its panic key.
---

# When the person speaks first

In a silent session the person at the computer cannot hear their screen reader
and cannot read the agent's chat window. For the length of the session, the
tools on this page are how the two of them talk.

## The agent tells

`announce` speaks a message, after a short tone, through NVDA, and it is heard
even in a silent session. There is no way to reply to it. It also resets the
[silence cap](/guide/capture/#the-silence-cap)'s clock, so an agent that keeps you
informed never runs into the cap.

What comes back confirms the message was **said**, never that it was heard.

## The agent asks

`ask_user` asks a question, or asks you to do something, and returns at once
with a ticket; `wait_for_user_reply` collects the answer. You hear two low beeps,
lower than an announcement's tone so you can tell them apart before the words
start, then the question and how to answer it.

To answer, press **NVDA+control+shift+a**, then:

- **A** to acknowledge: "I did it", with no words;
- **M** to answer in words. The message dialog opens with the question in it and
  focus on the quick replies, so **Yes** is one Enter away.

While a question is open your speech is given back, so you can do what was
asked. Only one question is open at a time, and one nobody answers expires
rather than leaving the agent waiting forever.

## You speak first

You do not have to wait to be asked. **NVDA+control+shift+a**, then **M**, opens
a dialog in which you write to the agent at any moment: to stop it, to point
something out, to say you need a minute. The session goes on, and you hear
everything while the dialog is open, even in a silent session.

The dialog has the agent's question, when there is one; a list of quick
replies, where Enter sends the one selected; a message field, where Enter sends
what you typed; and Cancel. The quick replies are *Yes*, *No*, *Done*, *Wait,
I'm checking something* and *Stop what you're doing*, and the **Quick
replies…** button in the bridge dialog edits them.

From the moment you press **M**, the floor is yours. Every command the agent
sends is refused, so nothing it does can land in your dialog. Once you send, it
cannot do anything on your computer until it has read what you wrote. If you
cancel, it is told you changed your mind.

The agent reads what you sent with `listen_to_user`. A well-behaved agent keeps
one waiting in the background for the whole session, so it hears you at once
even in the middle of other work. In Claude Code that works best with
`CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS` set to a few seconds, such as `5000`; the
[server page](/server/#staying-reachable-while-the-agent-works) explains why.

## The agent layer

**NVDA+control+shift+a** is the only key the add-on adds to NVDA. NVDA says
"Agent mode", and the next key decides what happens:

| Key | What it does |
| --- | --- |
| A | Acknowledges the agent's question. |
| M | Opens the message dialog. |
| C | Opens the bridge dialog. |
| S | Starts or stops the bridge. |
| P | Panic: stops the bridge, ends any session and gives your speech back. |
| H | Says the keys, and stays in the layer. |
| Escape | Leaves the layer. |

Panic does not depend on the agent, the server or the connection being healthy:
that is the point of it. You can reassign the gesture in NVDA's Input Gestures
dialog, under **NVDA MCP Bridge**.
