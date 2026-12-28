# How a plan qualifies

1. **Define permitted choices.** Start with the incumbent and the no-routing reference. Leave fixed tools and dependencies alone. The application supplies the entry observation. One binding shared by several stages must have one consistent assignment.
2. **Bound the search.** The [shortlist generator](../src/routing_optimizer/shortlist.py) enumerates small spaces and interleaves fixed and class-specific proposals when the approved limit is smaller. An unexplored plan has no measured score. Report the tested fraction.
3. **Grade selection cases.** Use the same final-answer rubric and service limits in every group. A cheap failure still incurs its execution charge. Never select on held-out answers.
4. **Freeze and validate.** Compare shortlisted plans on disjoint, matched cases. Review each class separately. A strong average cannot compensate for a required class failing its gate. Keep the incumbent when there is no qualifying reduction.
5. **Transfer evidence.** Send the validated packet to Routing Decider. Implementation, labour and future maintenance belong to that separate assessment.

## Execution cost

For each group, divide total execution charges and accepted answers separately by requests. Weight these two rates by the same workload mix and divide weighted cost by weighted acceptance. A missing charge or zero accepted answers cannot establish a saving. Count shared entry work once per applicable request and physical test spend once across the experiment.

[Ranking and tie breaks](ENTRY.md#read-the-result) · [Validator](../src/routing_optimizer/nomination.py) · [Search coverage](WORKSPACE.md#read-the-shortlist) · [Revalidation](WORKSPACE.md#review-and-retest)
