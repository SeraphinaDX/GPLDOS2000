// SPDX-License-Identifier: GPL-3.0-only
// Inspect saved analysis state without changing vendor bytes or function bodies.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.nio.charset.StandardCharsets;

public class DosBoundaryInspect extends GhidraScript {
 public void run() throws Exception {
  String[] args=getScriptArgs();
  try(PrintWriter report=new PrintWriter(new File(args[0]),StandardCharsets.UTF_8)) {
   for(String offset:new String[]{"46f9","470d","50c2","5107","5142","50fb"}) {
    Address address=toAddr(args[1]+":"+offset);
    Function at=getFunctionAt(address),containing=getFunctionContaining(address);
    report.println("Address="+address+" instruction="+getInstructionAt(address));
    report.println("At="+(at==null?"null":at.getEntryPoint()+" body="+at.getBody()));
    report.println("Containing="+(containing==null?"null":containing.getEntryPoint()+" body="+containing.getBody()));
    ReferenceIterator refs=currentProgram.getReferenceManager().getReferencesTo(address);
    while(refs.hasNext()) {
     Reference ref=refs.next();Function source=getFunctionContaining(ref.getFromAddress());
     report.println("Reference="+ref+" source function="+(source==null?"null":source.getEntryPoint()));
    }
   }
  }
 }
}
