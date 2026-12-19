import os

CPU_SHARE = 0.75  # fraction of the CPUs parallel work may use; the rest stays free for other users / programs


def usable_cpus(share: float = CPU_SHARE) -> int:
    """
    CPUs parallel work should use: `share` of the CPUs this process may run on, rounded down, at least 1
    (8 → 6, 4 → 3, 2 → 1). Leaves cores free for others on a shared machine.
    """
    cpus = getattr(os, "process_cpu_count", os.cpu_count)() or 1
    return max(1, int(cpus * share))
