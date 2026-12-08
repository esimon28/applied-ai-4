#!/usr/bin/env python3
"""
Skeleton Optimization Agent - Template for students to implement optimization algorithms

IMPORTANT: This is NOT an RL agent - it's a template for 
students to implement their own optimization algorithms (greedy, Hungarian, etc.)

This agent currently makes terrible decisions:
- Random staffing decisions
- No layout optimization 
- Ignores order priorities
- No intelligent assignment logic

Students should replace the naive methods with proper optimization algorithms.
"""

import numpy as np
from typing import Dict, Optional
from .standardized_agents import BaselineAgent

class SkeletonOptimizationAgent(BaselineAgent):
    """
    Template for students to implement their own optimization algorithms.
    
    Students should replace the naive methods with:
    - Economic models for staffing decisions
    - Hungarian algorithm for order assignment  
    - Greedy search for layout optimization
    - Multi-objective optimization techniques
    """
    
    def __init__(self, env):
        super().__init__(env)
        self.name = "StudentOptimization"
        
        # Enable unlimited hiring for true economic optimization
        self.env._unlimited_hiring = True
        
        # Students can add their own state tracking here
        self.performance_metrics = []
        self.decision_history = []
        
        # Students can add algorithm parameters here
        # Example: Hungarian algorithm matrices, greedy search parameters, etc.
        self.staffing_parameters = {
            'hire_threshold_ratio': 2.0,   # hire when queue > 2 orders per worker
            'fire_threshold_ratio': 0.5,   # fire when queue < 0.5 orders per worker
            'min_workers': 3,
            'max_workers': 10,
            'decision_interval': 25,
            'profit_threshold': 0
        }
        
        # Students can implement adaptive parameters that change based on performance
        self.adaptive_optimization_enabled = False
        
    def reset(self):
        """Reset agent state - students should expand this"""
        self.action_history = []
        self.reward_history = []
        # Layout optimization state is rebuilt for the new episode's grid
        self._layout_grid_ref = None
    
    def get_action(self, observation: Dict) -> Dict:
        """
        Generate action based on observation.
        Current implementation is intentionally terrible - students should improve!
        """
        
        # Extract basic info from observation
        current_timestep = observation['time'][0]
        financial_state = observation['financial']  # [profit, revenue, costs, burn_rate]
        queue_info = observation['order_queue']
        employee_info = observation['employees']
        
        action = {
            'staffing_action': self._get_layout_support_staffing_action(current_timestep),
            'layout_swap': self._get_naive_layout_action(current_timestep),
            'order_assignments': self._get_naive_order_assignments(queue_info, employee_info)
        }
        
        # TODO: Students should implement proper action recording for optimization
        self.action_history.append(action.copy())
        
        return action
    
    def _get_layout_support_staffing_action(self, current_timestep) -> int:
        """
        Minimal staffing fix so the layout optimizer has a chance to work.

        The original random staffing (_get_naive_staffing_action, kept below for
        reference) hires workers and managers ~30% of timesteps and bankrupts the
        warehouse within a few hundred steps, long before any layout change can
        pay off. This replacement keeps exactly one manager (needed to carry out
        layout swaps) and sizes the worker pool to the order queue.
        Full staffing optimization is Week 2 work.
        """
        if current_timestep % self.staffing_parameters['decision_interval'] != 0:
            return 0

        employees = self.env.employees
        num_managers = sum(1 for e in employees if e.is_manager)
        num_workers = len(employees) - num_managers
        queue_length = len(self.env.order_queue.orders)
        p = self.staffing_parameters

        if num_managers == 0:
            return 3  # Hire a manager: layout swaps need one
        if num_workers < p['min_workers']:
            return 1
        if queue_length > num_workers * p['hire_threshold_ratio'] and num_workers < p['max_workers']:
            return 1  # Queue is growing faster than workers can handle
        if (queue_length < num_workers * p['fire_threshold_ratio'] and num_workers > p['min_workers']):
            return 2  # Over-staffed: the environment fires an idle worker first
        return 0

    def _get_naive_staffing_action(self, financial_state, employee_info) -> int:
        """
        WEEK 2 STEP 1: Staffing decisions - students should improve this!
        
        Current problems:
        - Ignores queue length and workload
        - Random decisions regardless of profit
        - No consideration of employee efficiency
        """
        
        # TODO WEEK 2 STEP 1: Students should implement intelligent staffing logic
        # Current approach: Make random decisions based on "vibes"
        
        current_profit = financial_state[0]
        num_employees = np.sum(employee_info[:, 0] > 0)  # Count active employees
        
        # Terrible logic: Random decisions with slight bias
        # BUT: Hire managers more frequently so layout optimization can work
        has_manager = np.any(employee_info[:, 5] == 1)  # Check if we have a manager
        
        if np.random.random() < 0.3:  # 30% chance to hire
            if num_employees < 20:  # Don't go completely overboard
                return 1  # Hire worker
        elif np.random.random() < 0.1:  # 10% chance to fire
            if num_employees > 1:  # Don't fire everyone
                return 2  # Fire worker
        elif np.random.random() < 0.2:  # 20% chance to hire manager (increased from 5%)
            if not has_manager or num_employees > 10:  # Hire manager if we don't have one, or if we have lots of workers
                return 3  # Hire manager
        
        return 0  # No action
    
    def _get_naive_layout_action(self, current_timestep) -> list:
        """
        WEEK 1: Greedy layout optimization (frequency + co-occurrence).

        Objective: minimize the frequency-weighted walking distance between
        stored items and the truck bay, i.e. sum over cells of
        access_frequency(item in cell) x walking_distance(cell -> truck bay).

        Algorithm (greedy local search, one swap at a time):
          Phase 1 - Hot items toward delivery: evaluate every swap between a
                    "hot" item (top 25% by access frequency) and a closer cell
                    holding a colder item (or nothing). Pick the swap with the
                    largest benefit = (freq_hot - freq_cold) x distance_saved.
          Phase 2 - Co-occurrence clustering: if no hot-item swap is worth it,
                    move one item of a frequently co-ordered pair next to its
                    partner, as long as that does not push it farther from
                    delivery (so Phase 2 never undoes Phase 1).

        Swaps are only issued when a manager is idle (they carry them out) and
        the order queue is manageable, so manager time is never wasted.
        """
        grid = self.env.warehouse_grid

        # Layout state is rebuilt whenever the environment creates a new grid
        if getattr(self, '_layout_grid_ref', None) is not grid:
            self._init_layout_state()

        # Track layout quality every 100 steps (used for debugging / reflection)
        if current_timestep % 100 == 0:
            self.track_layout_performance()

        # Only start once there is enough demand data to trust the frequencies
        if current_timestep < self.layout_params['warmup_steps']:
            return [0, 0]

        # A swap only does something if a manager is idle to carry it out
        if not self._manager_is_idle():
            return [0, 0]

        # Only optimize when the queue is manageable
        queue_length = len(self.env.order_queue.orders)
        num_workers = sum(1 for e in self.env.employees if not e.is_manager)
        if queue_length > max(1, num_workers) * self.layout_params['queue_ratio_limit']:
            return [0, 0]

        # Phase 1: move hot items closer to delivery
        swap = self._find_frequency_swap()

        # Phase 2: cluster items that are frequently ordered together
        if swap is None and current_timestep - self._last_cooccurrence_step >= self.layout_params['cooccurrence_interval']:
            swap = self._find_cooccurrence_swap()
            if swap is not None:
                self._last_cooccurrence_step = current_timestep
                self.layout_stats['phase2_swaps'] += 1
        elif swap is not None:
            self.layout_stats['phase1_swaps'] += 1

        if swap is None:
            return [0, 0]

        self._record_swap(swap, current_timestep)
        return swap

    # ------------------------------------------------------------------
    # Layout optimization helpers
    # ------------------------------------------------------------------

    def _init_layout_state(self):
        """Precompute static layout data for the current grid."""
        grid = self.env.warehouse_grid
        self._layout_grid_ref = grid
        self.layout_params = {
            'warmup_steps': 30,           # wait for some access data first
            'hot_percentile': 75,         # top 25% of items are "hot"
            'min_distance_saved': 1,      # must move at least 1 step closer
            'min_benefit': 2.0,           # (freq diff) x (distance saved) threshold
            'queue_ratio_limit': 20.0,    # skip layout work if queue is exploding
            'swap_cooldown': 150,         # don't touch the same cell again too soon
            'cooccurrence_interval': 200, # Phase 2 runs less often than Phase 1
            'min_cooccurrence': 3,
            'min_pair_distance': 4,
        }
        self.layout_stats = {'phase1_swaps': 0, 'phase2_swaps': 0}
        self.layout_metrics = []
        self._recent_swap_cells = {}
        self._last_cooccurrence_step = -10**9

        # Storage cells
        self._storage_cells = [(x, y) for y in range(grid.height) for x in range(grid.width)
                               if grid.cell_types[y, x] == 1]
        self._delivery_positions = getattr(grid, 'truck_bay_positions',
                                           [(grid.width // 2, grid.height // 2)])
        # Walking distance from each storage cell to the nearest truck bay
        self._cell_cost = self._compute_walking_distances(grid)
        self._max_cost = max(self._cell_cost.values()) if self._cell_cost else 1

    def _compute_walking_distances(self, grid):
        """
        BFS over walkable cells from the truck bays. Storage cells are not
        walkable, so a cell's cost is 1 + the distance of its best walkable
        neighbour. This reflects how far a worker actually walks, which is
        more accurate than straight Manhattan distance around shelving.
        Falls back to Manhattan distance for unreachable cells.
        """
        from collections import deque
        INF = 10**9
        dist = np.full((grid.height, grid.width), INF, dtype=np.int64)
        q = deque()
        for (bx, by) in self._delivery_positions:
            dist[by, bx] = 0
            q.append((bx, by))
        while q:
            x, y = q.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if (0 <= nx < grid.width and 0 <= ny < grid.height and
                        dist[ny, nx] == INF and grid.cell_types[ny, nx] != 1):
                    dist[ny, nx] = dist[y, x] + 1
                    q.append((nx, ny))

        cost = {}
        for (x, y) in self._storage_cells:
            best = INF
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < grid.width and 0 <= ny < grid.height and dist[ny, nx] < INF:
                    best = min(best, dist[ny, nx] + 1)
            if best == INF:
                best = min(grid.manhattan_distance((x, y), d) for d in self._delivery_positions)
            cost[(x, y)] = int(best)
        return cost

    def _manager_is_idle(self) -> bool:
        try:
            from ..environment.employee import EmployeeState
        except ImportError:
            from environment.employee import EmployeeState
        # The environment always gives the swap to the FIRST manager it finds
        for emp in self.env.employees:
            if emp.is_manager:
                return emp.state == EmployeeState.IDLE
        return False

    def _cell_on_cooldown(self, cell) -> bool:
        last = self._recent_swap_cells.get(cell)
        return last is not None and self.env.current_timestep - last < self.layout_params['swap_cooldown']

    def _record_swap(self, swap, timestep):
        grid = self.env.warehouse_grid
        for idx in swap:
            self._recent_swap_cells[(idx % grid.width, idx // grid.width)] = timestep

    def _item_frequencies(self):
        """Per-cell demand: an item's access count split across its copies."""
        grid = self.env.warehouse_grid
        freq = grid.item_access_frequency
        copies = np.bincount(grid.item_grid[grid.item_grid >= 0].ravel(),
                             minlength=len(freq)).astype(float)
        copies[copies == 0] = 1.0
        return freq, freq / copies

    def _find_frequency_swap(self):
        """
        Phase 1 - greedy frequency-based optimization.
        Returns [hot_item_index, target_index] for the best swap, or None.
        """
        grid = self.env.warehouse_grid
        freq, per_copy = self._item_frequencies()
        active = per_copy[freq > 0]
        if active.size == 0:
            return None

        # Hot items = top 25% by (per-copy) access frequency
        hot_threshold = np.percentile(active, self.layout_params['hot_percentile'])

        def cell_value(pos):
            item = grid.item_grid[pos[1], pos[0]]
            return 0.0 if item < 0 else float(per_copy[item])

        best_benefit = self.layout_params['min_benefit']
        best_swap = None
        for hot_pos in self._storage_cells:
            hot_item = grid.item_grid[hot_pos[1], hot_pos[0]]
            if hot_item < 0 or self._cell_on_cooldown(hot_pos):
                continue
            hot_val = float(per_copy[hot_item])
            if hot_val < hot_threshold:
                continue
            swap = self._find_closer_position(hot_pos, hot_val, cell_value)
            if swap is not None and swap[0] > best_benefit:
                best_benefit, best_swap = swap
        return best_swap

    def _find_closer_position(self, current_pos, current_val, cell_value):
        """
        Exhaustive neighbourhood search: find the storage cell closer to
        delivery whose swap gives the largest drop in weighted distance.
        Returns (benefit, [current_index, target_index]) or None.
        """
        grid = self.env.warehouse_grid
        current_cost = self._cell_cost[current_pos]
        current_idx = current_pos[1] * grid.width + current_pos[0]

        best = None
        for cand in self._storage_cells:
            saved = current_cost - self._cell_cost[cand]
            if saved < self.layout_params['min_distance_saved'] or self._cell_on_cooldown(cand):
                continue
            cand_val = cell_value(cand)
            if cand_val >= current_val:
                continue  # only displace colder items (or empty cells)
            # Weighted-distance reduction from swapping the two cells
            benefit = (current_val - cand_val) * saved
            if best is None or benefit > best[0]:
                best = (benefit, [current_idx, cand[1] * grid.width + cand[0]])
        return best

    def _find_cooccurrence_swap(self):
        """
        Phase 2 - greedy co-occurrence clustering.
        Finds the frequently co-ordered pair with the highest
        co-occurrence x distance, then moves one item next to the other.
        """
        grid = self.env.warehouse_grid
        co = grid.item_cooccurrence
        if co.max() <= self.layout_params['min_cooccurrence']:
            return None
        _, per_copy = self._item_frequencies()

        # Nearest copies of each item type
        locations = {}
        for (x, y) in self._storage_cells:
            item = grid.item_grid[y, x]
            if item >= 0:
                locations.setdefault(int(item), []).append((x, y))

        best_benefit, best_swap = 0, None
        pairs = np.argwhere(np.triu(co, 1) > self.layout_params['min_cooccurrence'])
        for item1, item2 in pairs:
            if item1 not in locations or item2 not in locations:
                continue
            pos1, pos2 = min(((a, b) for a in locations[item1] for b in locations[item2]),
                             key=lambda ab: grid.manhattan_distance(ab[0], ab[1]))
            dist = grid.manhattan_distance(pos1, pos2)
            if dist <= self.layout_params['min_pair_distance']:
                continue
            benefit = co[item1, item2] * dist
            if benefit <= best_benefit:
                continue
            # Move the item that is farther from delivery next to its partner
            mover, anchor = (pos1, pos2) if self._cell_cost[pos1] >= self._cell_cost[pos2] else (pos2, pos1)
            swap = self._find_adjacent_slot(mover, anchor, per_copy)
            if swap is not None:
                best_benefit, best_swap = benefit, swap
        return best_swap

    def _find_adjacent_slot(self, mover, anchor, per_copy):
        """Find a cell near `anchor` that is no farther from delivery than
        `mover` and holds a colder item (or nothing)."""
        grid = self.env.warehouse_grid
        if self._cell_on_cooldown(mover):
            return None
        mover_item = grid.item_grid[mover[1], mover[0]]
        mover_val = per_copy[mover_item]
        candidates = sorted(
            (c for c in self._storage_cells
             if c != mover and c != anchor and grid.manhattan_distance(c, anchor) <= 2),
            key=lambda c: (grid.manhattan_distance(c, anchor), self._cell_cost[c]))
        for c in candidates:
            if self._cell_cost[c] > self._cell_cost[mover] or self._cell_on_cooldown(c):
                continue
            item = grid.item_grid[c[1], c[0]]
            if item < 0 or per_copy[item] < mover_val:
                return [mover[1] * grid.width + mover[0], c[1] * grid.width + c[0]]
        return None

    def track_layout_performance(self):
        """Record layout efficiency over time (for debugging and reflection)."""
        if not hasattr(self, 'layout_metrics'):
            self.layout_metrics = []
        self.layout_metrics.append({
            'timestep': self.env.current_timestep,
            'efficiency': self._calculate_layout_efficiency(),
            'phase1_swaps': self.layout_stats['phase1_swaps'],
            'phase2_swaps': self.layout_stats['phase2_swaps'],
        })

    def _calculate_layout_efficiency(self):
        """
        1 - (frequency-weighted average walking distance / max distance).
        Higher is better: hot items are sitting close to the truck bay.
        """
        grid = self.env.warehouse_grid
        _, per_copy = self._item_frequencies()
        total_w, total_wd = 0.0, 0.0
        for pos in self._storage_cells:
            item = grid.item_grid[pos[1], pos[0]]
            if item >= 0 and per_copy[item] > 0:
                total_w += per_copy[item]
                total_wd += per_copy[item] * self._cell_cost[pos]
        if total_w == 0:
            return 0.0
        return 1.0 - (total_wd / total_w) / self._max_cost
    
    def _get_naive_order_assignments(self, queue_info, employee_info) -> list:
        """
        WEEK 2 STEP 2: Order assignment - students should improve this!
        
        Current problems:
        - Ignores employee locations
        - No consideration of order priority/value
        - Random assignments regardless of efficiency
        - Doesn't check if employees are actually available
        """
        
        # TODO WEEK 2 STEP 2: Students should implement intelligent order assignment
        # Current approach: Random assignments
        
        assignments = [0] * 20  # No assignments by default
        
        # Count how many employees we have (very naive)
        num_employees = int(np.sum(employee_info[:, 0] > 0))
        
        # Randomly assign first few orders to first few employees
        if num_employees > 0:
            for i in range(min(3, num_employees)):  # Only assign 3 orders max
                if np.random.random() < 0.6:  # 60% chance to assign
                    assignments[i] = (i % num_employees) + 1  # Random employee
        
        return assignments
    
    def record_reward(self, reward: float):
        """
        WEEK 3 STEP 1: Reward tracking and learning - students should expand this
        
        TODO WEEK 3 STEP 1: Students should implement:
        - Proper reward tracking
        - Performance analysis
        - Adaptive parameter adjustment
        - Multi-objective optimization
        """
        self.reward_history.append(reward)
        
        # Skeleton optimization - doesn't actually learn anything useful
        if len(self.reward_history) > 10:
            # "Update" weights randomly (this doesn't actually improve performance)
            if reward > 0:
                self.staffing_weights += np.random.randn(4) * 0.01
                self.layout_weights += np.random.randn(3) * 0.01
    
    def should_update_policy(self) -> bool:
        """
        WEEK 3 STEP 2: Policy updates and adaptation - students should improve this
        
        TODO WEEK 3 STEP 2: Students should implement proper update schedules
        """
        return len(self.action_history) % 50 == 0  # Arbitrary update frequency
    
    def get_performance_metrics(self) -> Dict:
        """
        Get agent performance metrics for analysis
        Students can use this to debug their improvements
        """
        if not self.reward_history:
            return {"avg_reward": 0, "total_actions": 0}
        
        return {
            "avg_reward": np.mean(self.reward_history[-100:]),  # Last 100 rewards
            "total_actions": len(self.action_history),
            "exploration_rate": self.exploration_rate,
            "recent_performance": np.mean(self.reward_history[-10:]) if len(self.reward_history) >= 10 else 0
        }


def create_skeleton_optimization_agent(env) -> SkeletonOptimizationAgent:
    """Factory function to create skeleton Optimization agent"""
    return SkeletonOptimizationAgent(env)


# TODO: Students should implement these advanced components:

class StudentOptimizationAgent(SkeletonOptimizationAgent):
    """
    Template for students to implement their improved Optimization agent
    
    Suggested improvements:
    1. Replace random staffing with demand-based hiring
    2. Implement proper layout optimization using item frequencies
    3. Add distance-based order assignment
    4. Implement basic Q-optimization or policy gradients
    5. Add proper exploration vs exploitation balance
    """
    
    def __init__(self, env):
        super().__init__(env)
        self.name = "StudentOptimization"
        
        # TODO: Students implement these
        # self.q_table = {}
        # self.policy_network = SimpleNeuralNetwork()
        # self.experience_buffer = []
        # self.target_network = None
        
    def _get_improved_staffing_action(self, financial_state, employee_info, queue_info):
        """
        WEEK 2 STEP 1: Students implement intelligent staffing:
        - Hire when queue is growing
        - Fire when queue is empty for extended periods
        - Consider profit margins before hiring
        - Balance managers vs workers
        """
        pass
    
    def _get_improved_layout_action(self, observation):
        """
        WEEK 1 STEP 1: Students implement smart layout optimization:
        - Move frequently accessed items closer to delivery
        - Group items that are often ordered together
        - Only optimize when queue is manageable
        - Track swap effectiveness
        """
        pass
    
    def _get_improved_order_assignments(self, queue_info, employee_info):
        """
        WEEK 2 STEP 2: Students implement efficient order assignment:
        - Assign orders to closest available employees
        - Prioritize high-value or urgent orders
        - Consider employee current locations
        - Balance workload across employees
        """
        pass
    
    def learn_from_experience(self, state, action, reward, next_state, done):
        """
        WEEK 3 STEP 3: Students implement multi-objective optimization:
        - Performance trend analysis
        - Adaptive parameter tuning
        - Multi-objective trade-off handling
        - Robust optimization techniques
        """
        pass