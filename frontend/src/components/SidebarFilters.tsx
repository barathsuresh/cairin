import type { Guide } from "../lib/api";

interface Props {
  guides: Guide[];
  selected: string[];
  onChange: (selected: string[]) => void;
}

/**
 * Checkboxes that limit the search to some guides, grouped by tier.
 *
 * Selecting a tier selects all of its guides. With no selection, every guide
 * is searched.
 */
export function SidebarFilters({ guides, selected, onChange }: Props) {
  const tiers = [...new Set(guides.map((guide) => guide.tier))];

  /** Add or remove guides from the selection. */
  function toggle(names: string[], checked: boolean) {
    const others = selected.filter((name) => !names.includes(name));
    onChange(checked ? [...others, ...names] : others);
  }

  return (
    <div className="filters">
      {tiers.map((tier) => {
        const names = guides.filter((guide) => guide.tier === tier).map((guide) => guide.source);
        const count = names.filter((name) => selected.includes(name)).length;
        return (
          <fieldset key={tier}>
            <legend>
              <label>
                <input
                  type="checkbox"
                  checked={count === names.length}
                  ref={(box) => {
                    if (box) box.indeterminate = count > 0 && count < names.length;
                  }}
                  onChange={(event) => toggle(names, event.target.checked)}
                />
                {tier}
              </label>
            </legend>
            {names.map((name) => (
              <label key={name}>
                <input
                  type="checkbox"
                  checked={selected.includes(name)}
                  onChange={(event) => toggle([name], event.target.checked)}
                />
                {name}
              </label>
            ))}
          </fieldset>
        );
      })}
    </div>
  );
}
