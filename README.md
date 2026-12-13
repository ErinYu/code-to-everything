# Code to Everything

> **Status: hypothesis-first research draft.** The conclusions below state what we expect to find, not what we have measured. We will revise them once real-model evaluations are complete.

## Working Conclusions

### H1 — Coding ability transfers across domains

Models that are better at writing and debugging code are also better at constructing executable representations in vision, audio, geometry, and simulated embodied tasks. What transfers is the ability to express state, constraints, and rules as a program and revise that program when its behavior is wrong. The transfer is not uniform: it is strongest when the target task exposes rules the model can test through execution.

### H2 — Output fidelity and program reusability are distinct capabilities

A perfect render can leave the underlying rules unspecified. Two programs can produce the same image, clip, or trajectory and still behave differently when we move an object, change a constraint, or compose edits. Models that rank highest on initial output fidelity need not rank highest on intervention correctness, preservation of untouched behavior, or reuse. We expect rank reversals between fidelity and reuse to be the clearest evidence of this separation.

### H3 — Training with execution feedback improves transfer to unseen tasks

Reinforcement learning with execution feedback teaches models to write, test, and repair programs that generalize beyond the tasks used for training. The gain is not just better scores on familiar verifiers or more retries at inference time: it persists on held-out task families when models are given the same tools and inference budget. We expect this gain to be most visible when the program must adapt correctly to a new condition rather than reproduce a known output.

## TOE-Bench

TOE-Bench evaluates a model-generated program beyond its first output. It tests whether the program still behaves correctly after a targeted change, preserves behavior that was not meant to change, and can be reused under a new condition. It also asks when editing an existing program is more effective than regenerating one from scratch.

## Experimental Evidence

Real-model results, baselines, and reproducibility details will be added here. No model rankings or effect sizes are claimed in this draft.
