/**
 * The record's latest saved version, as Record History numbers it.
 *
 * `current_version` is the number the record's *next* save will get: it
 * starts at 1, and saving version 1 (first indexing) takes it to 2. Screens
 * that edit a record show it as is (the version being written); screens that
 * show a saved record use this. 0 means nothing has been saved yet.
 */
export function savedVersion(currentVersion: number | null | undefined): number {
  return Math.max((currentVersion ?? 1) - 1, 0);
}

/** "v3", or "—" before the first save. */
export function savedVersionLabel(currentVersion: number | null | undefined): string {
  const v = savedVersion(currentVersion);
  return v > 0 ? `v${v}` : "—";
}
