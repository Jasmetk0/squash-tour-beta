# Closed continuation-anchor reuse was not adopted

One offline exact Linux/Python 3.11.18 probe used the W23 closed partition
of the verified 128-player 16-Edition W24 synthetic density database
(SHA-256 `ef2e95e7ea3b310c46b670923d438aac4aa9fadd1a77cc9b576a0c1782a0acb2`).
It opened no HTTP server, started no full runtime and did not modify the source.
The private candidate was measured before the later custom-model negative
control; source checkpoint `0edffe40f3fd09abd2c2e52825f61527b50c0bb3`,
based on accepted product `f3cc4e806a420acd2c0a2d7bdb59606a9d82c9cc`.
No candidate runtime code is included here.

In the actual authenticated two-Edition/15-match projection both arms
performed all 90 continuation validations, with canonical anchor hashes
90→15. The complete ordered closed match/award projection matched
(SHA-256 `51d15b7defc70438e317cbd87b1a80a542eb787c3b1b4bdac8ce667e85a12ffd`).
On those already decoded real match inputs, sequential ABBA×2 medians for
720 anchor calls per leg were **0.10645→0.05618 process CPU s (−47.2%)**,
including guard serialization. The ordered anchor digests remained exact
(SHA-256 `03734729e66721a3127b4f30bdace24b8d794d5723e4492c93b102dce7d3d99c`).

This saves only about **4 ms per 15-match synthetic micro-scope** as tested
(four calls per record), while retaining 131,972 bytes of current input keys
in the real projection. Traced Python heap peak for the instrumented one-scope
component was **88,705→218,671 B**; this is not process RSS. Byte guards
must still serialize current contents each time, never trust frozen type
alone. Mutation, unusual serializers, invalid shapes, budget and scope
controls passed in the private candidate. Raw aggregate evidence SHA-256:
`66bcf79cf0a30ff1d6e628399ace8210498e022a663cdabd3ee46f35b64339b4`.

**Decision:** keep the existing code. There is no measured end-to-end cold
gain, and the absolute CPU reduction is too small to justify additional
retention and a second representation contract.
