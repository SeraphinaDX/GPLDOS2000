// SPDX-License-Identifier: GPL-3.0-only
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
public class DosContextAudit extends GhidraScript {
 public void run() throws Exception {
  File out=new File(getScriptArgs()[0]);out.mkdirs();
  try(PrintWriter p=new PrintWriter(new File(out,"context.txt"),StandardCharsets.UTF_8)) {
   for(String ip:new String[]{"0000","0012","0047","2b30","5f69","5f9b","7a0c"}) {
    Address a=toAddr("11f3:"+ip);p.println("Address="+a+" physical="+a.getOffset());
    for(String name:new String[]{"CS","DS"})p.println(name+"="+currentProgram.getProgramContext().getValue(currentProgram.getRegister(name),a,false));
    Instruction ins=getInstructionAt(a);p.println("Instruction="+ins);
    if(ins!=null)for(Reference r:ins.getReferencesFrom())p.println("Reference="+r.getToAddress()+" physical="+r.getToAddress().getOffset()+" type="+r.getReferenceType());
    if(ins!=null)for(ghidra.program.model.pcode.PcodeOp op:ins.getPcode())p.println("Pcode="+op);
   }
   p.println("Analysis options="+getCurrentAnalysisOptionsAndValues(currentProgram));
  }
 }
}
