"""The only place that talks to a solver.

A solver that runs out of time has not shown that a problem is impossible. Mixing the two up would
spoil every result that follows, so this file returns one of three plain answers.
"""

from dataclasses import dataclass

import pyomo.environ as pyo
from pyomo.contrib.solver.common.factory import SolverFactory
from pyomo.contrib.solver.common.results import SolutionStatus, TerminationCondition


@dataclass(frozen=True)
class Answer:
    status: str  # "found", "impossible" or "not settled"
    value: float | None  # objective of the loaded solution
    bound: float | None  # no solution can do better than this
    finished: bool  # True when the solver stopped by itself, not because time ran out


def solve(
    model: pyo.ConcreteModel,
    time_limit: float,
    gap: float = 1e-4,
    threads: int = 1,
    start: bool = False,
) -> Answer:
    """Solve a model. Its variables hold a new solution only when the status is "found".

    With `start`, the solver begins from the values the variables already hold.
    """
    highs = SolverFactory("highs")
    if not highs.available():
        raise RuntimeError("The HiGHS solver is missing. Install it with: pip install highspy")
    results = highs.solve(
        model,
        time_limit=time_limit,
        threads=threads,
        rel_gap=gap,
        warmstart_discrete_vars=start,
        load_solutions=False,
        raise_exception_on_nonoptimal_result=False,
    )
    finished = results.termination_condition in (
        TerminationCondition.convergenceCriteriaSatisfied,
        TerminationCondition.provenInfeasible,
    )
    if results.solution_status in (SolutionStatus.feasible, SolutionStatus.optimal):
        results.solution_loader.load_vars()
        return Answer("found", results.incumbent_objective, results.objective_bound, finished)
    if results.termination_condition == TerminationCondition.provenInfeasible:
        return Answer("impossible", None, None, finished)
    return Answer("not settled", None, results.objective_bound, finished)
