# BSCF design system

The homepage combines a dark scientific macro image, the radial BSCF mark, a three-line headline and two navigation choices. The visitor advances the carousel manually. Review [desktop](desktop.png), [tablet](tablet.png) and [mobile](mobile.png) previews.

| Role | Treatment |
| --- | --- |
| Foundation | Deep teal #041513 and #061B19 |
| Accent on dark | Champagne #E6C58E for calls to action, rules and emphasis |
| Accent on light | Bronze #805A22 |
| Reading surfaces | Warm white #FAF9F5 and soft grey #EEEFE9 |
| Display | Cormorant Garamond 500, italic for the final hero line |
| Body and controls | Inter 400–550, 16px base, 17px reading text |
| Arabic | Noto Sans Arabic with RTL flow, generous line height and no tracking |
| Buttons | Filled primary, outlined secondary and inline text links with arrows |
| Images | Local WebP, descriptive alt text, lazy loading below the fold |
| Navigation | Sticky bar, native disclosure menus, Escape dismissal and visible keyboard focus |

The shared stylesheet is `static/site.css`. Use the existing Jinja macros in `templates/site.html` for cards, links, questions, icons, branding and image descriptions. Latin and Arabic variable fonts and their licenses are in `static/fonts/`.

Above 1160px the header uses inline navigation and four focus cards. At 1160px the menu collapses and cards use two columns. At 900px reading layouts stack. At 670px a single column replaces the grids and the hero photograph moves above the title. Reduced-motion preferences disable smooth scrolling and transitions.

Check headings in both languages, preserve visible focus rings and confirm that card crops and text remain readable when editing copy. The hero keeps imagery on the opposite side of the text in Arabic.
