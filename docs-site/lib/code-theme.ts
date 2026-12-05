/**
 * The code colours, in the studio's materials (DESIGN.md): ink for code,
 * basswood ink for literals (the "string literals in basswood ink" of the
 * web site's code cards), faint ink for comments. No green: mat green is
 * for actions only. Every colour clears 4.5:1 on the sunk board of a well.
 */
export const papyrusCodeTheme = {
  name: "papyrus-light",
  type: "light" as const,
  colors: {
    "editor.background": "#ebe9e3",
    "editor.foreground": "#1b1c1e",
  },
  tokenColors: [
    { settings: { foreground: "#1b1c1e" } },
    {
      scope: ["comment", "punctuation.definition.comment"],
      settings: { foreground: "#646669" },
    },
    {
      scope: [
        "string",
        "string.quoted",
        "punctuation.definition.string",
        "constant.numeric",
        "constant.language",
        "constant.character",
        "markup.inline.raw",
      ],
      settings: { foreground: "#7a5523" },
    },
    {
      scope: ["punctuation", "meta.brace", "keyword.operator"],
      settings: { foreground: "#4a4c50" },
    },
    {
      scope: ["keyword", "storage", "storage.type", "storage.modifier"],
      settings: { foreground: "#1b1c1e", fontStyle: "bold" },
    },
  ],
};
