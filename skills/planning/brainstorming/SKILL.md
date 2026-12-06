---
name: brainstorming
description: Use when someone wants to brainstorm or shape an idea, feature or design, says "grill me" or "interview me", or has decisions to settle before anything is built. Interviews them one question at a time, each with a recommended answer, compares approaches, and ends with a design they have agreed to. Not for changes that are already fully specified and approved.
---

# Brainstorming

The goal is a design that the person agrees with and a builder can work from without coming back to ask. You get there by talking to the person: find out what they're after, settle the decisions that change the result, and write down what was agreed.

This needs the person in the conversation. If you're running unattended, as a job agent with no one to ask, don't simulate an interview. Write the open decisions into whatever handoff your workflow has for a human, and carry on only with what's already decided.

The skill stands on its own. It isn't a stage of the factory or any other pipeline, needs no other skill or tool, and doesn't create issues, branches or jobs. When the design is agreed, the person decides what happens to it.

## Before the first question

Read before you ask. Look at the request, anything they attached, earlier decisions in the conversation, and the parts of the project the idea would touch. Work out how those parts behave today.

- Anything the project or the conversation already answers is a fact, not a question. Use it, and say where it came from when it matters.
- A decision the person has already made stays made. Raise it again only if you find evidence that it can't work, and show that evidence.
- If the request is already complete and they've authorized the work, there's nothing to brainstorm. Do the work in the project's usual way.

## Find the why

What the person is trying to achieve shapes every later decision, so settle it first.

- If they've explained it, say it back in a sentence or two (what they want, for whom, and why) along with anything you found that bears on it: a constraint, a conflict, an easier route. Invite corrections, then move on.
- If it isn't clear, ask one open question about the purpose, in their words. Don't offer a list of guessed motives to pick from; the answer you need is theirs. For a team leave tracker, "Is this mainly so people can see who's away, or so managers can approve time off?" decides whether you're building a calendar or a workflow.

If they didn't ask for a discussion, offer them the way out: you can go ahead on stated assumptions instead. If they take it, list the assumptions that matter and proceed within what they've authorized, with no further approval gates.

## Settle decisions one question at a time

### Keep a decision tree

List the decisions that would change what gets built. Some depend on others: whether leave needs approval comes before who approves it. Track each decision as settled, delegated to you, or open. As you go, look for hidden assumptions, requirements that pull against each other, edge cases and failure modes, not only preferences.

### Pick the next question

The questions you can ask now are the open ones whose prerequisites are settled. Ask the most important of them, and only that one. After each answer, look at the tree again before choosing the next question, because answers settle, add and remove branches.

A good question:
- changes the result, and isn't answered by the request or the project;
- follows from their last answer or from something you found;
- is concrete. "What happens to a request when the approver is on leave?" beats "What are the approval rules?";
- offers options where the space is small, and says what each option costs when that isn't obvious;
- carries your recommendation, with the reason, worded so that "yes" accepts it.

```text
<the decision>: <the question, the options, and the consequence that matters>
I'd go with <answer>, because <reason>. "Yes" accepts that.
```

### Respond to the answer

| They… | You… |
|---|---|
| say "yes" or answer directly | Confirm it in one line, then ask the next question. No recap. |
| push back, ask something in return, or want to talk it through | Stay on this question. Answer them, show what each option leads to, and change your recommendation if they persuade you. Move on only once it's settled or they hand it to you. |
| give an answer that opens a new branch or breaks an earlier proposal | Say so in the one-line confirmation, then continue from the updated tree. |

Don't revisit settled answers unless new evidence or a changed requirement makes you.

### Play back what's settled

Every few answers, and whenever a branch is finished, list the decisions made so far, numbered, so the person can catch a mistake early.

### Know when it's done

Interviewing ends when every branch that matters is settled or explicitly delegated, and nothing consequential rests on a silent assumption. Give the full numbered list of decisions; it goes into the design. If they cut it short, list what you're assuming for the rest and stay within what they've authorized.

### Questions that aren't theirs to answer

Some questions are yours:
- **Facts:** go and find them. If one is still open, hold back the questions that depend on it and carry on with the others.
- **Process:** how to investigate, how to write things up, how much detail to show.
- **Implementation:** follow the person's lead. Someone who talks about tools and tradeoffs wants a say; someone who only talks about outcomes is probably leaving the how to you. Either way, stay with the project's existing stack and conventions, and label your own choices as yours, not theirs.

When they ask what you think, give a concrete proposal they can accept or change.

## Weigh the approaches

Once the purpose is clear, set out the realistic ways to get there, usually two or three, discarding any that fight the purpose or the project. If only one makes sense, say so instead of inventing rivals.

For each, describe what the result would look like and the main tradeoff, then recommend one. The person picks if the choice is theirs; if they've delegated it, state your pick and why. An approach they've already chosen stays chosen.

The chosen approach often raises new decisions about behaviour, scope or failures. Add them to the tree and keep asking, one at a time. For a small, clear idea, the recommendation and a short design can go in the same message.

## Show it when words won't do

- **A text sketch** (a layout, a flow, a schedule, a data shape) when a picture in characters makes it easier to follow.
- **A mockup or clickable prototype**, with whatever the host offers, when the decision is about how something looks or feels. If they'd rather stay in text, stay in text.
- **A throwaway spike** when only trying it will tell you whether it works or how it feels. Say what it will answer, keep it inside what they've agreed to explore, label it throwaway, and bring back what you learned. Never let a spike quietly become the real implementation.

Scope, requirements and tradeoffs stay in conversation; a question about a screen doesn't automatically need a browser.

## Write the design

Size it to the work: a few lines for a small change, enough for a builder to plan from on their own for a project. If the idea turns out to be several independent projects, agree on the order and design one at a time. If the scope grows, say so before the design does.

Include whichever of these apply:
- what it's for and why it matters;
- goals, non-goals, and results that would count as failure even if the code works;
- constraints and current behaviour to preserve;
- the approaches considered, the choice and why;
- how it behaves: the parts and how they interact;
- who decided what: the person's decisions, your assumptions, open questions, and what's left to the builder;
- how you'll know it works.

Save it where the project keeps designs. In a software project with no such place, use `docs/plans/YYYY-MM-DD-<topic>-design.md`; elsewhere, pick a sensible spot. A small design can live in the conversation. Writing the file doesn't authorize committing or publishing it.

## Read it as the builder

For anything substantial, read the design as someone who must plan the work from it alone and can't ask you. If an independent reviewer is available and allowed, give them the design and the project's constraints with this brief:

> Plan the work from this design. List only the questions a planner would have to guess at, where a wrong guess would change the plan, most important first, each with why it matters. Ignore anything left to the builder, routine implementation detail and wording. If nothing important is missing, say so.

Then sort the gaps:
- the conversation or project already answers it: write the answer into the design;
- it's a reasonable implementation call: make it and mark it as yours;
- only the person can decide: ask them, one question at a time, most important first, the same way as above, and update the design.

One pass is enough. This closes real gaps; it isn't a second interview. A small design only needs your own read-through.

## Agree, then build

Present the design with its assumptions and open choices easy to spot, and get the person's agreement to that concrete design before building anything. Reading, investigating and agreed spikes can happen earlier. Agreeing to an idea isn't agreeing to details they haven't seen.

Don't ask again for approval they've already given, or after they've told you to use your judgment. If all they wanted was the discussion or the design, that's the deliverable.

When they want it built, plan it the way the project normally plans work: the changes, their order, the checks, and what done looks like. Keep any undecided product question visible; don't bury it in a task.
