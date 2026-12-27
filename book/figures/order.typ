#import "style.typ": *
#let a = csv("../sources/arena-20261227.tsv", delimiter: "\t").slice(1).filter(row => row.at(12) == "accepted")
#let num(s, rate, unit) = float(s.split(" ").first()) * if s.ends-with(unit) { rate } else { 1 }
#let effort = a.sorted(key: row => num(row.at(14), 1000, "T")).map(row => row.first())
#let elapsed = a.sorted(key: row => num(row.at(13), 60, "min")).map(row => row.first())
#let shown = ("lean-meat", "lojok", "orleans", "pluplu", "aitp", "slean")
#let other = elapsed.filter(n => n in shown)
#let names = ("lean-meat","lojok","Orleans","PluPlu","AITP","slean")
#show: body => art(182,body)
#tag(15,14,"BY INSTRUCTIONS")
#tag(262,14,"BY ELAPSED TIME")
#bar(15,30,380,.7,light)
#for i in (0,1,3,4,5,2) {
  let n = shown.at(i)
  let j = other.position(p => p == n)
  let l = effort.position(p => p == n) + 1
  let r = elapsed.position(p => p == n) + 1
  let special = n == "orleans"
  let c = if special { amber } else { blue }
  let stroke = if special { amber } else { rgb("#78959d") }
  let y = 46 + i * 20
  let z = 46 + j * 20
  let t = if special { 2.9 } else { 1 }
  word(15,y - 4.7,str(l),color: c,font: mono,bold:true)
  word(39,y - 4.7,names.at(i),color: c,bold:special)
  word(293,z - 4.7,names.at(i),color: c,bold:special)
  word(376,z - 4.7,str(r),color:c,font:mono,bold:true)
  pen(112,y,281,z,stroke,t:t)
  dot(112,y,t + 1.65,stroke)
  dot(281,z,t + 1.65,stroke)
}
#word(15,162,"Six selected checkers  /  Places among 32 that accepted Mathlib  /  27 Dec 2026",size:8.8,color:muted)
