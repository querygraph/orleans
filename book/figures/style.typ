#let blue = rgb("#082f4a")
#let teal = rgb("#086169")
#let amber = rgb("#a44812")
#let gold = rgb("#edab36")
#let dark = rgb("#12364c")
#let light = rgb("#c7dadb")
#let cream = rgb("#f7f3eb")
#let muted = rgb("#4a6572")
#let sans = ("Avenir Next", "Helvetica Neue")
#let mono = "Menlo"
#let art(h, body) = {
  set page(width: 410pt, height: h * 1pt, margin: 0pt, fill: cream)
  set text(font: sans, size: 10pt, fill: dark)
  set par(leading: 3.1pt)
  body
}
#let put(x,y,thing) = place(left + top, dx: x * 1pt, dy: y * 1pt, thing)
#let dot(x,y,r,c) = put(x - r, y - r, circle(radius: r*1pt, fill: c))
#let bar(x, y, w, h, c) = put(x,y,rect(width: w*1pt,height: h*1pt,fill: c))
#let pen(x, y, x2, y2, c, t: .8) = put(0,0,line(start: (x*1pt,y*1pt), end: (x2*1pt,y2*1pt), stroke: t * 1pt + c))
#let tag(x,y,s,color: teal) = put(x,y,text(font: sans,size: 8.3pt,tracking:.72pt,fill: color,weight: "bold",s))
#let word(x,y,s,size:10.3,color:blue,font:sans,bold:false) = put(x,y,
  text(font:font,size:size*1pt,fill:color,weight: if bold {"bold"} else {"regular"},s))
#let node(x,y,w,h,c,s,fg: white,size:10.4,font:sans) = put(x,y,block(width: w*1pt,height: h*1pt,fill: c,
    align(center + horizon, text(fill: fg,size:size*1pt,weight:"bold",font:font,s))))
#let arrow(x1, y, x2, c:teal) = {
  pen(x1,y,x2,y,c,t:1.35)
  let d = if x1 < x2 { 1 } else { -1 }
  pen(x2,y,x2 - d*4,y - 3,c,t:1.35)
  pen(x2,y,x2 - d*4,y + 3,c,t:1.35)
}
