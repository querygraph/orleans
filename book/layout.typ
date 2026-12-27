#let navy = rgb("#082f4a")
#let ink = rgb("#182f3c")
#let teal = rgb("#056269")
#let ochre = rgb("#96511f")
#let gold = rgb("#eeb046")
#let sand = rgb("#f7f3eb")
#let mist = rgb("#d2dfe2")
#let serif = ("STIX Two Text", "Libertinus Serif", "STIX Two Math")
#let sans = ("Avenir Next", "Helvetica Neue")
#let mono = ("Menlo", "STIX Two Math")
#let rule(ink: mist) = line(length: 100%, stroke: .6pt + ink)
#let label(words, color: teal, size: 8.3pt) = text(font: sans, weight: "bold", fill: color,
  size: size, tracking: 1.03pt, words)
#let horizon(w, color: gold) = box(width: w, height: w / 2, clip: true)[
  #place(top + center, circle(radius: w / 2, fill: color))
]
#let chapnum(n) = if n < 10 { "0" + str(n) } else { str(n) }
#let parts = ("Checking Mathlib", "Continuous proving", "Laboratory")
#let part(n) = if n <= 9 { 0 } else if n <= 16 { 1 } else { 2 }
#let partlabel(n) = if n < 17 { "PART " + numbering("I", part(n)+1) + "   /   " + upper(parts.at(part(n))) } else { "SOURCES AND METHOD" }
#let chapters = heading.where(level: 1)
#set document(title: "Orleans", author: "Alexy Khrabrov", description: "Lean 4 implemented in Rattle")
#set page(width: 528pt, height: 792pt, margin: (x: 59pt, top: 60pt, bottom: 59pt))
#set text(lang: "en", font: serif, size: 12.15pt, fill: ink)
#set par(leading: .53em, spacing: .89em, justify: true)
#set enum(spacing: .56em, indent: 4pt)
#set list(spacing: .56em, indent: 3pt)
#show link: set text(fill: teal)
#show strong: set text(fill: navy)
#show raw: set text(font: mono, size: .805em, fill: navy)
#show raw.where(block: true): it => block(
  width: 100%, inset: (x: 12pt, y: 9pt), fill: sand, stroke: (left: 1.7pt + gold),
  above: 11pt, below: 11pt, breakable: false,
)[
  #set par(justify: false, leading: .43em)
  #show raw: set text(font: mono, size: 9.15pt)
  #it
]
#show quote.where(block: true): it => block(inset: (x: 15pt, y: 4pt), stroke: (left: 2pt + gold))[
  #set text(style: "italic", size: 13pt, fill: navy)
  #it.body
]
#set table(inset: (x: 6.4pt, y: 4.7pt), stroke: none, fill: (x, y) =>
  if y == 0 { navy } else if calc.odd(y) { sand } else { rgb("#fbfcfc") })
#show table: set text(font: sans, size: 9.35pt, number-width: "tabular")
#show table: set par(justify: false, leading: .45em)
#show table: it => {
  show raw: set text(size: 8.35pt)
  it
}
#show table.cell.where(y: 0): set text(fill: white, weight: "bold")
#show figure: set block(above: 13pt, below: 13pt)
#show figure.caption: set text(font: sans, size: 9.1pt, fill: teal)
#show figure.caption: set par(justify: false, leading: .45em)
#show figure.caption: set align(left)
#show image: set image(width: 100%)
#show heading: set text(font: sans, fill: navy, weight: "bold")
#show heading: set par(justify: false, leading: .33em)
#show heading.where(level: 2): set text(size: 15pt, fill: ochre)
#show heading.where(level: 2): set block(above: 18pt, below: 9pt, sticky: true)
#show heading.where(level: 3): set text(size: 12.3pt, fill: teal)
#counter(page).update(2)
#{
  set par(justify: false)
  set text(font: sans, fill: navy)
  v(7pt)
  label("FIRST PAIR PRESS", color: navy, size: 9pt)
  h(1fr)
  label("FORMAL VERIFICATION", color: navy, size: 9pt)
  v(-3pt)
  rule()
  v(78pt)
  align(center)[
    #horizon(102pt)
    #v(-7pt)
    #rule(ink: gold)
    #v(-10pt)
    #text(size: 62pt, weight: "bold", tracking: -.9pt)[$title$]
    #v(0pt)
    #text(size: 18.2pt, fill: teal, weight: "medium")[$subtitle$]
    #v(33pt)
    #text(size: 17pt, font: serif, style: "italic")[$for(author)$$author$$endfor$]
  ]
  v(1fr)
  rule(ink: gold)
  v(4pt)
  grid(columns: (1fr, auto), row-gutter: 4pt,
    [#text(size: 10.7pt, weight: "bold")[$firstpair-publisher$]],
    [#text(size: 10.7pt)[#link("$firstpair-publisher-url$".replace("\/", "/"))[firstpair.press]]],
    [#text(size: 9.4pt)[Version $firstpair-version$]],
    [#align(right, text(size: 9.4pt)[#link("https://chiefscientist.org/")[chiefscientist.org]])]
  )
  v(1pt)
  text(size: 8.1pt, font: mono)[Source commit $firstpair-commit$]
}
#pagebreak()
#{
  set text(font: sans)
  set par(justify: false, leading: 1pt, spacing: 1pt)
  label("ORLEANS", color: ochre)
  v(10pt)
  text(size: 29.5pt, weight: "bold", fill: navy)[Contents]
  v(7pt)
  context {
    for (i, chapter) in query(chapters).enumerate() {
      let n = i + 1
      if n in (1, 10, 17) {
        v(16pt)
        label(partlabel(n), color: ochre)
        v(6pt)
        rule(ink: gold)
        v(7pt)
      }
      let pos = chapter.location()
      link(pos, block(width: 100%,
        grid(columns: (27pt, 1fr, 30pt),
          align(left, text(font: mono, size: 9.6pt, fill: teal, if n == 17 { "·" } else { chapnum(n) })),
          text(font: serif, size: 13pt, fill: ink, chapter.body),
          align(right, text(font: sans, size: 10pt, fill: navy, str(pos.page()+1))),
        )
      ))
      v(10.4pt)
    }
  }
}
#pagebreak()
#set page(
  header: context {
    let current = here().page()
    let prior = query(chapters).filter(ch => ch.location().page() <= current)
    if prior.len() > 0 {
      let chap = prior.last()
      if chap.location().page() < here().page() {
        set text(font: sans, size: 8.9pt, fill: navy)
        label("ORLEANS", color: navy)
        h(1fr)
        chap.body
        v(-4pt)
        rule()
      }
    }
  },
  footer: context {
    let current = here().page()
    let sections = query(chapters).filter(ch => ch.location().page() <= current)
    let n = calc.max(1, sections.len())
    set text(font: sans, size: 9.4pt, fill: navy)
    rule()
    v(-4pt)
    label(upper(parts.at(part(n))), size: 7.7pt)
    h(1fr)
    horizon(12pt)
    h(6pt)
    text(weight: "bold", counter(page).display("1"))
  }
)
#show heading.where(level: 1): it => {
  pagebreak(weak: true)
  context {
    let n = query(selector(chapters).before(it.location(), inclusive: true)).len()
    block(width: 100%, below: 20pt, sticky: true)[
      #label(if n <= 16 { "CHAPTER " + chapnum(n) } else { "APPENDIX" }, color: ochre, size: 9pt)
      #h(1fr)
      #horizon(30pt)
      #v(-6pt)
      #rule(ink: gold)
      #v(3pt)
      #text(size: 25pt, weight: "bold", tracking: -.24pt, it.body)
    ]
  }
}
$body$
