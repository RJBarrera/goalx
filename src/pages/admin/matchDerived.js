function integerValue(value) {
  if (typeof value !== "string" || !/^\d+$/.test(value)) return null;
  const parsed = Number(value);
  return Number.isSafeInteger(parsed) ? parsed : null;
}

function sum(first, second) {
  const left = integerValue(first);
  const right = integerValue(second);
  if (left === null || right === null || !Number.isSafeInteger(left + right)) {
    return "";
  }
  return left + right;
}

function remaining(total, onTarget) {
  const count = integerValue(total);
  const target = integerValue(onTarget);
  if (count === null || target === null || target > count) return "";
  return count - target;
}

export function deriveMatchValues(values) {
  return {
    total_corners: sum(values.home_corners, values.away_corners),
    total_cards: sum(values.home_cards, values.away_cards),
    home_shots_off: remaining(values.home_shots_total, values.home_sont),
    away_shots_off: remaining(values.away_shots_total, values.away_sont),
  };
}
