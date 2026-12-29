/**
 * The tag tray's groups. DOM-free (tests/js/tag_groups.test.mjs).
 *
 * `groups` lists tags that belong together, [["caller", "player"], ["go",
 * "freeze"]]: from the host (the chat model's [GAME_SETTINGS:] tag_groups, or
 * an example's profile) or from py/runtime.py for a built-in game.
 */

/**
 * tags split as groups says. A tag the game does not read is left out, one
 * listed twice shows once, and those in no group come last, together, in the
 * order the game uses them. Without groups: one group.
 * @param {string[]} tags
 * @param {string[][] | null | undefined} groups
 * @returns {string[][]}
 */
export function groupTags(tags, groups) {
  const left = new Set(tags);
  const out = [];
  for (const g of Array.isArray(groups) ? groups : []) {
    const got = (Array.isArray(g) ? g : []).filter((t) => left.delete(t));
    if (got.length) out.push(got);
  }
  if (left.size) out.push([...left]);
  return out;
}

/**
 * Runtime capabilities with a host's profile over them. A game loaded as
 * source hides its own tag; profile.resetTag puts that one back for a game
 * that starts over with it (caps.ownTag: only while the code still reads it).
 */
export function mergeProfile(caps, profile) {
  const out = { ...caps, ...(profile || {}) };
  if (out.resetTag !== caps.ownTag) out.resetTag = null;
  if (out.resetTag && !out.nfcTags.includes(out.resetTag)) out.nfcTags = [...out.nfcTags, out.resetTag];
  return out;
}
