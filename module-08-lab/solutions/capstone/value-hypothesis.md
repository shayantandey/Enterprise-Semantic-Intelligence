# Business value hypothesis

Worked example. Corvane Pharma is fictional. No baseline in this document was measured: where a number would go, the text says how it will be obtained.

## Hypothesis

If the eight analysts in Group Finance and Customer Service use the assistant for questions about the return rate and return reviews, then the manual investigation effort for each "why does this return figure differ from yours" request falls by half within two reporting quarters.

## Baseline

Not yet taken. The steward of the returns domain logs every such request for one quarter before the assistant is offered: who asked, what was compared, the person-hours until the difference was explained. The expected volume is unknown, and the first quarter's log decides whether the sample is large enough to conclude anything.

## Measurement approach

Unit: person-hours for each investigation request, from the same log. Sample: every request in the quarter, with none left out. Follow-up: the two quarters after the assistant is offered, the same quarters of the reporting calendar being compared where possible. Reported as medians with the count of requests, and with a Wilson interval for the share of requests closed within one working day. A second measure is taken beside it: the wrong-answer rate, from a weekly random sample of 20 production answers reviewed by the steward.

## Cost side

Cost per successful answer on the held-out set: 0.000008 USD, at an assumed compute rate of 0.20 USD an hour and with no model calls. With a model planner the token cost will dominate and must be measured. The larger cost is people: the steward's review of 20 answers a week, the maintenance of three question sets, the pipeline and the on-call rota. These are estimated in hours a month before the hypothesis is tested, and the saving is reported net of them.

## What would prove it wrong

Investigation effort for each request does not fall, or falls and the number of requests rises so that total effort is unchanged. Or the weekly sample shows a wrong-answer rate whose interval is not clearly below the rate of the reports the assistant replaces. In either case the returns domain is withdrawn from the assistant and the definition work is kept.
