/** Preserve the UTF-16 order of stored identifiers across browser locales. */
export function compareCodeUnits(left: string, right: string): number {
  if (left === right) return 0
  return left < right ? -1 : 1
}
