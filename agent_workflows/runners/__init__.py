"""Host runner driver subpackage (`agent_workflows/runners/<host>.py`).

Each canonical runner identifier registered in
`agent_workflows.runner_profiles.RUNNER_REGISTRY` and
`agent_workflows.run_dispatch.RUNNER_ADAPTERS` maps to its own driver module in
this subpackage (for example `agent_workflows.runners.oc` and
`agent_workflows.runners.agy`).

Keep this package initializer free of eager submodule imports. Importing a host
driver here would break peer-driver import independence and introduce an import
cycle with `agent_workflows.host_sandbox_profile`.
"""
