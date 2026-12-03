# Tether patch overlay

This directory holds small, reviewable patches applied to the pinned upstream
Tether v1.3.3 checkout by future SIMBridge build workflows.

Rules:

- Never patch the upstream checkout invisibly; every change must be represented
  here or in a documented source import.
- Keep patches ordered and independently buildable.
- Preserve MIT notices and upstream attribution.
- Do not copy iTell implementation code, credentials, certificates, private
  protocol material, or licensing logic. iTell is a behavioral/architectural
  reference only.
- Each patch must include a device test and a rollback path.
- Do not remove Tether's default-dialer implementation until Call Companion
  behavior is verified on the Galaxy A54.

The first source patch will implement a separately selectable Call Companion
experiment. The current commit intentionally contains no speculative Telecom
patch: the exact Android API/permission flow must be validated before it is
applied to the call service.
