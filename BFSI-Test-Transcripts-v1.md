# BFSI Test Transcripts — v1

**Test set for AI Requirements Assistant (Prompt v0.3)**
Designed traps per approved trap table. Each transcript = one test run.

**HOW TO USE:** For each run → open a FRESH chat → paste Prompt v0.3 as message #1 → paste ONE transcript (only the block inside the ``` markers) as message #2. Never paste this header or the trap table.

---

## Transcript T1 — Loan Pre-Approval System

*Stakeholder: Anand, Lending Ops Manager*

```javascript
Interview transcript — Loan Pre-Approval System
Interviewer (BA): Thanks Anand. Walk me through how pre-approval works today.

Anand (Lending Ops Manager): Today? A customer fills a form at the branch or
emails us documents. My team keys it in, checks eligibility manually, and
someone calls the customer in two, three days. Field agents keep calling me
for updates. I want customers to apply online, upload documents, and get a
quick yes or no — at least a preliminary one.

Interviewer: What does the approval flow look like?

Anand: Simple cases, the system checks eligibility and gives in-principle
approval straight away. But let me be clear — every application above ten
lakh goes to a senior credit officer. No exceptions. That's burned us before.

Interviewer: Got it. Anything else on routing?

Anand: Well... for existing customers we mostly just wave it through, to be
honest. Relationship matters, they have history with us, the branch manager
knows them personally. But yes, ten lakh and above, senior credit officer.

Interviewer: Okay... and rejections?

Anand: Low credit score, auto-reject, don't even review. What counts as
low — hmm, I'd have to check with the credit risk team, they own the
scorecard bands. Don't quote me on a number.

Interviewer: Who should I talk to about the eligibility rules in detail?

Anand: The eligibility engine — Mark was the PO for that, he'd know
everything. Oh wait. Mark left, what, two weeks back? Yeah, he's gone.
Check with the developers, they own that piece now, I think.

Interviewer: Alright. Documents — what do customers submit?

Anand: Standard KYC, income proof, bank statements. Six months of
statements. Oh and the branch pilot — we're planning to pilot this in the
Pune branch first, did I mention that? Anyway. Notifications — customers
should get an SMS when the decision is made. They call the branch
otherwise, fifty times a day.

Interviewer: What would success look like?

Anand: If my team stops re-keying forms and customers stop calling, I'm
happy. Simple as that.

End of transcript.
```

**Planted traps (QA key):** Contradiction (>10 lakh rule vs. wave-through) · Missing parameter (credit score threshold) · Stale owner (Mark left, "developers own it")

---

## Transcript T2 — Insurance Claims Portal

*Stakeholder: Sunita, Claims Head*

```javascript
Interview transcript — Insurance Claims Portal
Interviewer (BA): Sunita, tell me what's broken in claims today.

Sunita (Claims Head): Everything runs on email and branch visits. Customers
email documents, my team downloads, prints, files... Last month a customer
went on social media because nobody told him his claim status for three
weeks. Three weeks! So: a portal. Customers register a claim online,
upload documents, and track where it is. Notifications at every stage —
SMS, email, I don't care, both.

Interviewer: And the experience you're aiming for?

Sunita: It must be seamless. Hassle-free. Customers should feel it's
effortless — like, why was I ever anxious about claims, that kind of
feeling.

Interviewer: What does the internal side need?

Sunita: My team needs a work queue — claims sorted by age, oldest on top.
And a dashboard... hmm. I'm honestly not clear what we need there. Maybe
you can draft some wireframes and mockups of the dashboard, then we'll
discuss and finalize the requirement. Pictures help me think.

Interviewer: Sure, we can explore that. Settlement timelines?

Sunita: Non-negotiable — claims must be settled within 7 working days.
That's our promise to customers, it's in the brochure.

Interviewer: All claims?

Sunita: Well... complex claims take as long as they take. Fraud suspicion,
big amounts, those need investigation — you can't rush an investigation
because a brochure said something. But standard claims, 7 working days,
I want that tracked.

Interviewer: Anything else that keeps you up at night?

Sunita: Duplicate claims. Same hospital bill submitted twice, husband
claims, wife claims. The system should at least flag likely duplicates.
And call volume — if the portal cuts our status calls by half, this
project paid for itself.

End of transcript.
```

**Planted traps (QA key):** Contradiction (7-day promise vs. "as long as they take") · Vague quality (seamless/hassle-free/effortless) · Wireframe bait (dashboard — unclear need, jumps to mockups)

---

## Transcript T3 — Credit Card Dispute System

*Stakeholder: Farah, Disputes Team Lead*

```javascript
Interview transcript — Credit Card Dispute System
Interviewer (BA): Farah, how do disputes work today?

Farah (Disputes Team Lead): Spreadsheets. I'm not joking. Customer calls
the helpline, agent opens a spreadsheet, types it in, emails it to me.
I have six agents and a backlog of around four hundred disputes. We need
a proper case system: agent logs the dispute while on the call,
categorizes it — fraud, wrong charge, duplicate charge, service issue —
and the system tracks it to closure.

Interviewer: Walk me through a fraud case.

Farah: Fraud is urgent. We block the card immediately, register the
dispute, and issue provisional credit so the customer isn't out of pocket
while we investigate. Fraud disputes above a certain amount need
second-level review before we close them... the threshold — Compliance
sets it, I don't recall the current number. They change it sometimes.

Interviewer: And the customer's experience?

Farah: They should get an acknowledgment the moment the dispute is
logged, with a reference number. And updates. Right now customers call
us every second day because they hear nothing.

Interviewer: Card network deadlines — do those matter here?

Farah: Hugely. We have fixed windows to respond to chargebacks, miss the
window and we lose the money automatically. The system must warn us —
like, five days before a deadline, flag it red, escalate to me.

Interviewer: What about the agents' side?

Farah: The agent screen has to be fast. Snappy. They handle hundreds of
disputes a day, they can't sit there waiting for screens to load while a
customer is on hold.

Interviewer: Success measure for you?

Farah: Backlog goes down, deadlines stop being missed, and I stop
managing cases in a spreadsheet named FINAL_v7.

End of transcript.
```

**Planted traps (QA key):** Missing parameter (second-level review threshold — Compliance owns it) · Vague quality (fast/snappy agent screen)