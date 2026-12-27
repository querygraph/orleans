#import "style.typ": *
#show: body => art(208,body)
#tag(14,14,"ONE CANDIDATE, THREE QUESTIONS")
#bar(14,31,382,.7,light)
#node(14,90,96,44,blue,"0.1.1",size:14)
#word(16,143,"68c2d7fea893…",size:9,font:mono,color:muted)
#pen(110,112,126,112,teal,t:1.35)
#pen(126,62,126,162,teal,t:1.35)
#for (i,t) in (("Library","d618633e8d6f","Can we prove its contracts?"),
             ("Tests","49065f3397f4","Do the test callers meet them?"),
             ("Program","fe19c6a72524","Which executable did we run?")).enumerate() {
  let y = 62 + i * 50
  let c = if i == 2 { amber } else { teal }
  arrow(126,y,144,c:c)
  node(150,y - 13,67,26,c,t.first())
  word(229,y - 11,t.at(1) + "…",font:mono,bold:true,size:9.6,color:c)
  word(229,y + 4,t.last(),size:9.2)
}
#bar(14,184,382,.7,light)
#word(14,192,"The first two labels identify proof inputs. The last identifies the bytes of the program.",size:8.6,color:muted)
