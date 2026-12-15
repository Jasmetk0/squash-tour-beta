# Browser checks on two independent Drafts

The [input map](https://github.com/Jasmetk0/squash-tour-beta/pull/2224) and the [roster correction](https://github.com/Jasmetk0/squash-tour-beta/pull/2226) have separate histories. Both start from `642e209574408af660c8c44713e6e6133812aad9`. No new selector replaces the existing six hybrid filters.

## What ran

I dispatched the 14 affected workflows in small batches on `b6881bac54fe7aebef3d4c752df9b51cb6d42403`. The [job record](browser-inputs.json) binds each checkout and normalized command in the log to the exact workflow blob and timed step. All 14 reached a browser command. Thirteen succeeded. One stopped early. The sum of job durations was **3,676 seconds**, or 61.27 job-minutes, including the failed 78 seconds. The 14 commands account for 2,997 of those seconds. Total creation-to-start intervals were 25 seconds. The 841 seconds from first creation to final completion include submission gaps. A manual run does not exercise automatic path decisions. The input map adds literal helper paths and has no measured saving.

The [cohort failure](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455216172/job/152238420828) occurred when the legacy CSS selector matched none of 25 valid links in the first 552-player country roster page. The nominal 1,000 players refer to the generated world. Return navigation added by #1656 follows the ID in each link. Its path had not reached this workflow. The [independent review](independent-cohort-31b45336.json) records the checks retained on the corrected path and the remaining display-label limits.

## Recheck

The [fresh cohort run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49458950730/job/152250932455) on `3fa3cd8ceaad4481e823e77b67b60a0be920bec3` passed. Its workflow file exactly matches the original integration branch. The [record](cohort.json) includes the checkout, command header, completion marker and step timestamps. The job took 177 seconds, including 144 seconds for the browser scenario. It started two seconds after creation. The workflow elapsed time was 181 seconds.

Do not subtract the short failure from the successful run to infer a performance regression. Only the successful job reached the ranking and restart checks. The other thirteen workflows have no new result for this second checkout. No billing data, CPU, RSS or disk counters were available for these browser jobs. No browser trace, synthetic database or complete private response is included.
