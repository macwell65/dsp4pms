import pcbnew,sys
b=pcbnew.LoadBoard(sys.argv[1])
boxes=[]
for f in b.GetFootprints():
    cy=f.GetCourtyard(pcbnew.F_CrtYd)
    bb=cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False,False)
    boxes.append((f.GetReference(),bb))
ov=[(boxes[i][0],boxes[j][0]) for i in range(len(boxes)) for j in range(i+1,len(boxes)) if boxes[i][1].Intersects(boxes[j][1])]
print('overlaps',len(ov),ov[:40])
print('outside',[(r,round(pcbnew.ToMM(bb.GetX()),1),round(pcbnew.ToMM(bb.GetY()),1),round(pcbnew.ToMM(bb.GetRight()),1),round(pcbnew.ToMM(bb.GetBottom()),1)) for r,bb in boxes if bb.GetX()<0 or bb.GetY()<0 or pcbnew.ToMM(bb.GetRight())>230 or pcbnew.ToMM(bb.GetBottom())>150])
