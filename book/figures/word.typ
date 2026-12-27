#import "style.typ": *
#show: body => art(146,body)
#let v = 3 * calc.pow(2,27) + 13
#let s = ("0" * (32 - str(v, base:2).len())) + str(v, base:2)
#tag(14,12,"COUNT")
#tag(85,12,"HEAD ROW")
#word(306,11,"0x" + str(v,base:16),font:mono,bold:true)
#for i in range(32) {
  let x = 14 + i * 11.7 + if i > 4 { 7 } else { 0 }
  let c = if i < 5 { gold } else { blue }
  node(x,34,11.3,25,c,s.at(i),fg:if i < 5 {blue} else {white},font:mono,size:10)
}
#word(14,66,"31",size:8.8,font:mono,color:muted)
#word(59,66,"27",size:8.8,font:mono,color:muted)
#word(80,66,"26",size:8.8,font:mono,color:muted)
#word(387,66,"0",size:8.8,font:mono,color:muted)
#bar(14,84,381,.7,light)
#word(14,95,"3",size:20,bold:true,color:amber)
#word(34,98,"arguments",bold:true)
#word(151,95,"13",size:20,bold:true,color:teal)
#word(181,98,"is the row to visit first",bold:true)
#word(14,125,"Length 32 or head row 134,217,728?  Save zero and follow the links.",size:9.35,color:muted)
