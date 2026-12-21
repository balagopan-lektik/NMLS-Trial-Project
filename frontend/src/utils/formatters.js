export function hasValue(value) {
  return (
    value !== null &&
    value !== undefined &&
    (typeof value !== "string" || value.trim() !== "")
  );
}

export function humanize(value) {
  return value.replaceAll("_", " ");
}

export function formatValue(value) {
  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }
  return value;
}

export function formatCount(value) {
  return typeof value === "number"
    ? new Intl.NumberFormat("en-US").format(value)
    : value;
}

export function formatDate(value) {
  if (typeof value !== "string") {
    return value;
  }
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
  return match ? `${match[2]}/${match[3]}/${match[1]}` : value;
}

export function getBranchUrl(value) {
  if (typeof value !== "string" || !value.trim()) {
    return null;
  }
  const branchPath = value.trim();
  const nmlsOrigin = "https://www.nmlsconsumeraccess.org";
  if (branchPath.startsWith("/") && !branchPath.startsWith("//")) {
    return `${nmlsOrigin}${branchPath}`;
  }
  try {
    const url = new URL(branchPath);
    return url.origin === nmlsOrigin && url.pathname.startsWith("/")
      ? url.href
      : null;
  } catch {
    return null;
  }
}
