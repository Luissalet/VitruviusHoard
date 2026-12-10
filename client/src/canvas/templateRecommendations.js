export function preferredRecommendation(rows) {
  const preferred = rows.find(row => row.feature_coverage?.matched > 0);
  if (preferred) return preferred;
  return rows.find(row => !row.feature_coverage?.requested);
}
