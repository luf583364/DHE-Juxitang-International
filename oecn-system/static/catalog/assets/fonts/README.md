# Homepage header fonts

Both fonts are self-hosted variable WOFF subsets, used by the homepage
header. FontTools 4.63.0 produced them;
no new runtime dependency is required.

- `manrope-latin-variable-v1.woff`: Manrope, weights 200–800, printable ASCII.
  Source: https://github.com/google/fonts/tree/main/ofl/manrope
  License: `Manrope-OFL.txt`.
- `source-han-header-sc-variable-v1.woff`: Simplified Chinese glyphs from
  Adobe Source Han Sans CN, weights 250–900, covering the Chinese characters
  in `home.html`'s header (navigation, quote action, language toggle) and
  the cover's material labels.
  Source: https://github.com/adobe-fonts/source-han-sans/tree/release/Variable/TTF/Subset
  License: `SourceHanSans-OFL.txt`.
  The derived subset's font names are `OECN Header Sans SC` to respect the
  reserved font name `Source`. Original copyright metadata is retained.

When adding Chinese header labels, regenerate this subset from the upstream
font with FontTools, retain the renamed family and accompanying license.
Characters outside the subset fall back to the existing system sans font.
