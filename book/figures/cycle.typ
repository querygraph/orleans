#import "style.typ": *
#show: body => art(216,body)
#tag(14,14,"CONTINUOUS PROVING THROUGH A RELEASE")
#bar(14,31,382,.7,light)
#for (i,t) in (("CI", "A change", "Build and test", "Can I still use it?", "Prove the library and", "the customer’s example."),
            ("CD", "A candidate", "Pack for delivery", "What left the shop?", "Prove the unpacked copy.", "Identify the executable."),
            ("LATER", "A new version", "Resolve versions again", "What changed?", "Try both selections.", "Recheck the callers.")).enumerate() {
  let x = 14 + 132*i
  tag(x,43,t.at(0),color:if i==2 {amber} else {muted})
  word(x,57,t.at(1),bold:true,size:10.6)
  node(x,75,118,23,if i == 2 {amber} else {blue},t.at(2),size:9.8)
  if i < 2 { arrow(x+120,86.5,x+130,c:muted) }
  pen(x+59,98,x+59,112,teal,t:1.3)
  dot(x+59,112,3,teal)
  word(x,125,t.at(3),color:teal,bold:true,size:10.1)
  word(x,143,t.at(4),size:9.3)
  word(x,156,t.at(5),size:9.3)
}
#pen(14,112,396,112,teal,t:1.3)
#node(14,180,35,22,teal,"CP")
#word(58,187,"Keep each claim together with its inputs, its answer and the date.",size:10.1,bold:true)
