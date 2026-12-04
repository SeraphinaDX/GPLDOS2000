// SPDX-License-Identifier: GPL-3.0-only
// Analyze a captured unpacked entry segment with measured CS/DS and entry IP.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.*;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;

public class RuntimeDosInspect extends GhidraScript {
 public void run() throws Exception {
  File output=new File(getScriptArgs()[0]);output.mkdirs();
  String[] args=getScriptArgs(); int cs=Integer.parseInt(args[1],16); int ds=Integer.parseInt(args[3],16);
  Address entry=toAddr(args[1]+":"+args[2]);
  for(String name:new String[]{"CS","DS"})
   currentProgram.getProgramContext().setValue(currentProgram.getRegister(name),currentProgram.getMinAddress(),currentProgram.getMaxAddress(),BigInteger.valueOf(name.equals("CS")?cs:ds));
  disassemble(entry);Function f=getFunctionAt(entry);
  if(f==null)f=createFunction(entry,"unpacked_entry_candidate");
  analyzeChanges(currentProgram);
  try(PrintWriter report=new PrintWriter(new File(output,"analysis.txt"),StandardCharsets.UTF_8)) {
   report.println("Language="+currentProgram.getLanguageID()+"; measured entry="+entry);
   report.println("CS/DS from controlled replay. Only entry CS segment imported; PSP/data/other code segments may be absent. Static pseudocode is not a runtime behavior trace.");
   report.println("Entry created="+(f!=null));if(f==null)return;
   report.println("Body="+f.getBody());
   try(PrintWriter asm=new PrintWriter(new File(output,"unpacked-entry.asm"),StandardCharsets.UTF_8)) {
    InstructionIterator it=currentProgram.getListing().getInstructions(f.getBody(),true);
    while(it.hasNext()){Instruction ins=it.next();asm.println(ins.getAddress()+"  "+ins);}
   }
   DecompInterface di=new DecompInterface();di.openProgram(currentProgram);
   try {
    DecompileResults r=di.decompileFunction(f,45,monitor);
    report.println("Completed="+r.decompileCompleted()+"; error="+r.getErrorMessage());
    if(r.decompileCompleted()&&r.getDecompiledFunction()!=null)
     try(PrintWriter c=new PrintWriter(new File(output,"unpacked-entry.c"),StandardCharsets.UTF_8)){c.print(r.getDecompiledFunction().getC());}
   } finally {di.dispose();}
  }
 }
}
