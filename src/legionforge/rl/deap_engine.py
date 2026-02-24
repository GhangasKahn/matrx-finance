from __future__ import annotations

import random
from dataclasses import dataclass

try:
    from deap import base, creator, tools  # type: ignore
except Exception:  # pragma: no cover
    base = creator = tools = None


@dataclass(slots=True)
class GenomeResult:
    genome: list[float]
    fitness: float


class PromptMutationEngine:
    """Genetic optimization over prompt hyperparameters and policy knobs."""

    def __init__(self, dimensions: int = 8, seed: int = 7) -> None:
        random.seed(seed)
        self.dimensions = dimensions
        self.has_deap = bool(base and creator and tools)
        if self.has_deap:
            self.toolbox = base.Toolbox()
            if not hasattr(creator, "FitnessMax"):
                creator.create("FitnessMax", base.Fitness, weights=(1.0,))
            if not hasattr(creator, "Individual"):
                creator.create("Individual", list, fitness=creator.FitnessMax)

            self.toolbox.register("attr_float", random.random)
            self.toolbox.register(
                "individual", tools.initRepeat, creator.Individual, self.toolbox.attr_float, n=dimensions
            )
            self.toolbox.register("population", tools.initRepeat, list, self.toolbox.individual)
            self.toolbox.register("mate", tools.cxBlend, alpha=0.4)
            self.toolbox.register("mutate", tools.mutGaussian, mu=0.0, sigma=0.15, indpb=0.25)
            self.toolbox.register("select", tools.selTournament, tournsize=3)
            self.toolbox.register("evaluate", self._evaluate)

    @staticmethod
    def _evaluate(individual: list[float]) -> tuple[float]:
        score = 0.0
        for i, value in enumerate(individual):
            target = 0.6 if i % 2 == 0 else 0.4
            score += max(0.0, 1.0 - abs(value - target))
        return (score / len(individual),)

    def _evolve_without_deap(self, generations: int, population_size: int) -> GenomeResult:
        population: list[list[float]] = [
            [random.random() for _ in range(self.dimensions)] for _ in range(population_size)
        ]

        def fit(genome: list[float]) -> float:
            return float(self._evaluate(genome)[0])

        for _ in range(generations):
            population.sort(key=fit, reverse=True)
            elites = population[: max(2, population_size // 5)]
            new_population = elites.copy()
            while len(new_population) < population_size:
                parent = random.choice(elites).copy()
                idx = random.randrange(self.dimensions)
                parent[idx] = min(1.0, max(0.0, parent[idx] + random.uniform(-0.2, 0.2)))
                new_population.append(parent)
            population = new_population

        best = max(population, key=fit)
        return GenomeResult(genome=best, fitness=fit(best))

    def evolve(self, generations: int = 10, population_size: int = 32) -> GenomeResult:
        if not self.has_deap:
            return self._evolve_without_deap(generations, population_size)

        population = self.toolbox.population(n=population_size)
        for ind in population:
            ind.fitness.values = self.toolbox.evaluate(ind)

        for _ in range(generations):
            offspring = self.toolbox.select(population, len(population))
            offspring = list(map(self.toolbox.clone, offspring))

            for c1, c2 in zip(offspring[::2], offspring[1::2], strict=False):
                if random.random() < 0.7:
                    self.toolbox.mate(c1, c2)
                    del c1.fitness.values
                    del c2.fitness.values

            for mutant in offspring:
                if random.random() < 0.35:
                    self.toolbox.mutate(mutant)
                    del mutant.fitness.values

            invalid = [ind for ind in offspring if not ind.fitness.valid]
            for ind in invalid:
                ind.fitness.values = self.toolbox.evaluate(ind)

            population[:] = offspring

        best = tools.selBest(population, 1)[0]
        return GenomeResult(genome=list(best), fitness=float(best.fitness.values[0]))
