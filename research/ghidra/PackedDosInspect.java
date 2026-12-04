// SPDX-License-Identifier: GPL-3.0-only
// Analyze the entry of a PKLITE-bearing MZ load module, not an unpacked program.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.*;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;

public class PackedDosInspect extends GhidraScript {
 public void run() throws Exception {
  File output=new File(getScriptArgs()[0]);output.mkdirs();
  Address entry=toAddr("0ff0:0100");
  for(String name:new String[]{"CS","DS"})
   currentProgram.getProgramContext().setValue(currentProgram.getRegister(name),currentProgram.getMinAddress(),currentProgram.getMaxAddress(),BigInteger.valueOf(0xff0));
  disassemble(entry);Function f=getFunctionAt(entry);
  if(f==null)f=createFunction(entry,"packed_entry_candidate");
  analyzeChanges(currentProgram);
  try(PrintWriter report=new PrintWriter(new File(output,"analysis.txt"),StandardCharsets.UTF_8)) {
   report.println("Language="+currentProgram.getLanguageID()+"; load module at1000:0000; entry alias0ff0:0100.");
   report.println("CS=DS=0ff0 analyst-selected MZ launch context; PSP memory not imported. No runtime execution or unpacked application discovery.");
   report.println("Entry created="+(f!=null));if(f==null)return;
   report.println("Body="+f.getBody());
   try(PrintWriter asm=new PrintWriter(new File(output,"packed-entry.asm"),StandardCharsets.UTF_8)) {
    InstructionIterator it=currentProgram.getListing().getInstructions(f.getBody(),true);
    while(it.hasNext()){Instruction ins=it.next();asm.println(ins.getAddress()+"  "+ins);}
   }
   DecompInterface di=new DecompInterface();di.openProgram(currentProgram);
   try {
    DecompileResults r=di.decompileFunction(f,45,monitor);
    report.println("Completed="+r.decompileCompleted()+"; error="+r.getErrorMessage());
    if(r.decompileCompleted()&&r.getDecompiledFunction()!=null)
     try(PrintWriter c=new PrintWriter(new File(output,"packed-entry.c"),StandardCharsets.UTF_8)){c.print(r.getDecompiledFunction().getC());}
   } finally {di.dispose();}
  }
 }
}
