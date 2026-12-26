# Content fragment spec (androiddevtools.com English site)

Each page body lives in `repo/en_site/content/<key>.html` (keys come from `pages.json`). A fragment is ONLY the inner body HTML:
NO `<html>`, NO `<h1>` (the generator renders h1 + lead from pages.json), NO scripts, NO inline styles, NO images.

Allowed tags: h2, h3, p, ul, ol, li, a, strong, em, code, pre>code, table/thead/tbody/tr/th/td, blockquote,
`<div class="note">...</div>` (callout), and FAQ items:
`<div class="faq-item"><h3>Question?</h3><p>Answer.</p></div>` (the generator builds FAQPage JSON-LD from these; put them under a final `<h2>FAQ</h2>`; 4-6 items; answers plain text + optional <code>).
Escape `<`, `>`, `&` inside code blocks (&lt; &gt; &amp;). Use `<pre><code class="lang-bash">`, lang-kotlin, lang-yaml, lang-powershell, lang-properties, lang-groovy where useful.

Internal links: only to these clean paths (no .html):
/ /android-studio /sdk-platform-tools /android-sdk /android-emulator /ndk /gradle-jdk
/guides/agp-gradle-jdk-compatibility /guides/adb-fastboot-cheat-sheet /guides/ci-cd-headless-android-sdk
/guides/android-emulator-performance /guides/verify-sha256-checksums /guides/multiple-android-studio-versions
/guides/gradle-build-optimization /guides/ndk-abi-splits /tools/dev-and-design /about /privacy /terms /sponsor
Cross-link relevant pages naturally (3-6 internal links per page). External links: only well-known official/primary sources
(developer.android.com, gradle.org, adoptium.net, github.com project pages, official tool sites). Do not invent URLs; use only URLs you are confident exist (prefer site roots or stable doc roots like https://developer.android.com/studio/command-line).

Hard rules:
- 100% original wording, written from practical experience. Do NOT copy or closely paraphrase official docs. Facts (flags, property names, version numbers) are fine; prose and structure must be your own.
- Do not state anything you are not sure about. If a version-specific detail may have changed, say "check the official release notes" and link the root page. Never fabricate version numbers, URLs, benchmarks or statistics.
- Words: guides and tools page >= 1000 visible words (aim 1100-1500); download-page prose >= 450 words (excluding tables); about/terms/privacy/sponsor as long as needed to be complete (privacy >= 600, terms >= 400, about >= 400, sponsor >= 300).
- Include copy-pasteable commands/snippets where relevant, with a short explanation of what each does and what output to expect.
- Tone: clear, direct, practitioner-to-practitioner. English (US). No hype, no filler, no "In today's fast-paced world", no emojis.
- Never mention Adsterra, popunders, affiliate programs, or any ad network. Never include an email address (use GitHub Issues: https://github.com/inferjay/AndroidDevTools/issues).
- Never promote cracking, piracy, license bypass or reverse engineering of other people's apps. Where APK inspection tools appear, frame them for analysing your OWN builds, size optimisation and authorised security review.
- Do not hotlink images. Do not use the Android robot logo or imply endorsement by Google. Trademarks: "Android", "Android Studio", "Google Play" belong to Google LLC.
- Download pages: put the literal token `{{DOWNLOADS}}` on its own line exactly once, where the generator should inject the verified download tables. Write prose before AND after it (before: how to choose; after: install, verify, troubleshoot, FAQ).

Verified facts you may rely on (as of 2026-12-26, from Google's official feeds):
- SDK Platform-Tools latest: r37.0.4 (Windows/macOS/Linux zips on dl.google.com/android/repository/).
- Command-line Tools latest: 24.0 (file suffix 17093898_latest.zip), for Windows, macOS (Apple Silicon & Intel), Linux.
- Build-Tools stable recent: 37.0.0, 36.1.0, 36.0.0, 35.0.1, 34.0.0, 33.0.3.
- NDK latest stable per major: r30 (30.0.16248370), r29 (29.0.14206865), r28c (28.2.13676358), r27d (27.3.13750724), r26d (26.3.11579264), r25c (25.2.9519653).
- Android Studio: stable "Rabbit 3 | 2026.2.3 Patch 1" (Dec 17 2026); Installers for Windows (.exe/.zip), macOS Apple Silicon (.dmg), macOS Intel (.dmg), Linux (.tar.gz), ChromeOS (.deb). Studio checksums are SHA-256; SDK repository zips (platform-tools, cmdline-tools, build-tools, NDK) list SHA-1; emulator builds list SHA-256.
Avoid asserting other "latest version" numbers (Gradle, AGP, JDK) as current; speak in terms of rules and ranges you are certain of, and tell readers where to confirm.
