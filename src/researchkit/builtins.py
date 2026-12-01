"""Imports every built-in adapter module so each registers itself with its registry."""

import researchkit.agents.heuristic
import researchkit.agents.rules
import researchkit.core.trace
import researchkit.llm.scripted
import researchkit.orchestrators
import researchkit.tools.fixture  # noqa: F401
