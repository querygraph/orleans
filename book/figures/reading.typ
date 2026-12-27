#import "style.typ": *
#show: body => art(182,body)
#tag(14,13,"WHAT A WORKER MAY READ")
#tag(310,13,"ONE VIEW",color:amber)
#for i in range(13) {
  let x = 14 + 29.55*i
  let color = if i < 5 { teal } else if i in (5,8,10) { light } else { blue }
  node(x,56,27.3,27,color,str(i+76),fg:if color == light {blue} else {white},font:mono)
}
#tag(14,34,"READY THROUGH 80")
#tag(238,34,"FINISHED OUT OF ORDER",color:blue)
#pen(160,28,160,91,amber,t:1.9)
#word(14,99,"A finished page after a gap stays outside the view.",bold:true)
#bar(14,120,10,10,teal)
#word(30,120,"Visible to K2",size:9.35)
#bar(141,120,10,10,light)
#word(157,120,"Incomplete",size:9.35)
#bar(259,120,10,10,blue)
#word(275,120,"Finished, still hidden",size:9.35)
#bar(14,141,381,.7,light)
#word(14,153,"When 81 finishes, 82 and 83 can come into view with it. Page 84 still holds up 85.",size:8.85,color:muted)
