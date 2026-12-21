/** Üstten görünüşte latte art'lı fincan (kalp deseni). Dekoratif; ekran okuyuculardan gizlenir. */
export function LatteArt({ size = 112, dark = false, handle = true }: { size?: number; dark?: boolean; handle?: boolean }) {
  const saucer = dark ? "#5a3a28" : "#e9dcc8";
  const cup = dark ? "#efe3d1" : "#fbf6ee";
  const coffee = "#9a603a";
  const foam = "#f6ead9";
  return (
    <svg width={size} height={size} viewBox="0 0 200 200" aria-hidden="true" style={{ flex: "none" }}>
      <circle cx="100" cy="100" r="96" fill={saucer} />
      {handle && <rect x="160" y="88" width="34" height="24" rx="12" fill={cup} />}
      <circle cx="100" cy="100" r="74" fill={cup} />
      <circle cx="100" cy="100" r="62" fill={coffee} />
      <path d="M100 156C58 126 54 88 78 82C91 79 100 89 100 97C100 89 109 79 122 82C146 88 142 126 100 156Z" fill={foam} />
      <path d="M100 142C78 122 76 102 89 98C95 97 100 102 100 107C100 102 105 97 111 98C124 102 122 122 100 142Z" fill={coffee} />
      <path d="M100 128C88 117 87 108 94 106C97 105 100 108 100 111C100 108 103 105 106 106C113 108 112 117 100 128Z" fill={foam} />
    </svg>
  );
}
