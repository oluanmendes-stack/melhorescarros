import { CarData } from './excel-utils';

export interface PreferenceRanking {
  quilometragem: number;
  motor: number;
  portas: number;
  ano: number;
}

export interface ScoredCar extends CarData {
  score: number;
  scoreBreakdown: {
    kmScore: number;
    motorScore: number;
    portasScore: number;
    anoScore: number;
  };
}

/**
 * Extract numeric value from string (e.g., "55.086 km" -> 55086)
 */
function extractNumeric(value: string): number {
  const matches = value.match(/\d+/g);
  if (!matches) return 0;
  return parseInt(matches.join(''), 10);
}

/**
 * Normalize a preference value to 0-100 scale
 * Lower is better for KM, higher is better for others
 */
function normalizeValue(value: number, type: 'km' | 'motor' | 'portas' | 'ano', allValues: number[]): number {
  if (allValues.length === 0) return 50;

  const min = Math.min(...allValues);
  const max = Math.max(...allValues);
  const range = max - min || 1;

  if (type === 'km') {
    // For KM: lower is better, so invert the score
    return 100 - ((value - min) / range) * 100;
  } else {
    // For motor, portas, ano: higher is better
    return ((value - min) / range) * 100;
  }
}

/**
 * Calculate comprehensive score for a car based on user preferences
 */
export function calculateCarScore(
  car: CarData,
  ranking: PreferenceRanking,
  allCars: CarData[],
): ScoredCar {
  // Extract values from all cars for normalization
  const allKMs = allCars
    .map((c) => extractNumeric(c.km || '0'))
    .filter((km) => km > 0);
  const allMotors = allCars
    .map((c) => extractNumeric(c.motor || '0'))
    .filter((m) => m > 0);
  const allPortas = allCars
    .map((c) => extractNumeric(c.portas || '0'))
    .filter((p) => p > 0);
  const allAnos = allCars
    .map((c) => extractNumeric(c.ano || '0'))
    .filter((a) => a > 0);

  // Extract car values
  const carKm = extractNumeric(car.km || '0');
  const carMotor = extractNumeric(car.motor || '0');
  const carPortas = extractNumeric(car.portas || '0');
  const carAno = extractNumeric(car.ano || '0');

  // Normalize scores (0-100)
  const kmScore = allKMs.length > 0 ? normalizeValue(carKm, 'km', allKMs) : 50;
  const motorScore = allMotors.length > 0 ? normalizeValue(carMotor, 'motor', allMotors) : 50;
  const portasScore = allPortas.length > 0 ? normalizeValue(carPortas, 'portas', allPortas) : 50;
  const anoScore = allAnos.length > 0 ? normalizeValue(carAno, 'ano', allAnos) : 50;

  // Calculate weighted score using ranking weights
  // Weights: higher number = higher importance
  const totalWeight = ranking.quilometragem + ranking.motor + ranking.portas + ranking.ano;
  const weightedScore =
    (kmScore * ranking.quilometragem +
      motorScore * ranking.motor +
      portasScore * ranking.portas +
      anoScore * ranking.ano) /
    totalWeight;

  return {
    ...car,
    score: Math.round(weightedScore),
    scoreBreakdown: {
      kmScore: Math.round(kmScore),
      motorScore: Math.round(motorScore),
      portasScore: Math.round(portasScore),
      anoScore: Math.round(anoScore),
    },
  };
}

/**
 * Score all cars and return sorted by score (highest first)
 */
export function scoreAndRankCars(
  cars: CarData[],
  ranking: PreferenceRanking,
): ScoredCar[] {
  return cars
    .map((car) => calculateCarScore(car, ranking, cars))
    .sort((a, b) => b.score - a.score);
}

/**
 * Get the best car (highest score)
 */
export function getBestCar(
  cars: CarData[],
  ranking: PreferenceRanking,
): ScoredCar | null {
  if (cars.length === 0) return null;
  const scored = scoreAndRankCars(cars, ranking);
  return scored[0];
}

/**
 * Load ranking from localStorage
 */
export function loadRankingFromStorage(): PreferenceRanking {
  try {
    const stored = localStorage.getItem('mc:preference-ranking:v1');
    if (stored) {
      return JSON.parse(stored);
    }
  } catch (e) {
    console.warn('Failed to load ranking from storage:', e);
  }
  // Default ranking
  return {
    quilometragem: 4,
    motor: 3,
    portas: 2,
    ano: 1,
  };
}

/**
 * Save ranking to localStorage
 */
export function saveRankingToStorage(ranking: PreferenceRanking): void {
  try {
    localStorage.setItem('mc:preference-ranking:v1', JSON.stringify(ranking));
  } catch (e) {
    console.warn('Failed to save ranking to storage:', e);
  }
}
