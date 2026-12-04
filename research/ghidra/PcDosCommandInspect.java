// SPDX-License-Identifier: GPL-3.0-only
// Analysis script only. Outputs are recovered vendor pseudocode, not clone source.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.*;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;

public class PcDosCommandInspect extends GhidraScript {
 public void run() throws Exception {
  String[] args=getScriptArgs(); File out=new File(args[0]); out.mkdirs();
  boolean resident=args[1].equals("resident"); int segment=resident?0x1000:0x2000;
  String[][] seeds=resident?new String[][]{{"15c0","startup_candidate"}}:
   new String[][]{{"11b3","dir_candidate"},{"1d69","type_candidate"},{"1fa1","ver_candidate"},
    {"2770","cd_candidate"},{"2421","exit_candidate"},{"39fd","echo_candidate"}};
  if(args.length>2) {
   String[] entries=args[2].split(","); seeds=new String[entries.length][2];
   for(int i=0;i<entries.length;i++)seeds[i]=entries[i].split(":",2);
  }
  try(PrintWriter report=new PrintWriter(new File(out,"analysis.txt"),StandardCharsets.UTF_8)) {
   report.println("Language: "+currentProgram.getLanguageID());
   report.println("Static analyst-selected segment="+Integer.toHexString(segment)+"; CS/DS context is an assumption, not runtime measurement. ES/SS remain unknown.");
   report.println("Names from prior byte/dispatch map; indirect targets, resident/transient gateways, segment relocation and function boundaries remain incomplete.");
   for(String name:new String[]{"CS","DS"})
    currentProgram.getProgramContext().setValue(currentProgram.getRegister(name),currentProgram.getMinAddress(),currentProgram.getMaxAddress(),BigInteger.valueOf(segment));
   for(String[] seed:seeds) {
    Address address=toAddr(String.format("%04x:%s",segment,seed[0]));
    disassemble(address); Function f=getFunctionAt(address);
    if(f==null)f=createFunction(address,seed[1]);
    else f.setName(seed[1],ghidra.program.model.symbol.SourceType.USER_DEFINED);
    report.println(seed[1]+" "+address+" created="+(f!=null));
   }
   analyzeChanges(currentProgram);
   DecompInterface decompiler=new DecompInterface(); decompiler.openProgram(currentProgram);
   try {
    for(String[] seed:seeds) {
     Address address=toAddr(String.format("%04x:%s",segment,seed[0])); Function f=getFunctionAt(address);
     if(f==null)continue;
     report.println(seed[1]+" body="+f.getBody());
     try(PrintWriter asm=new PrintWriter(new File(out,seed[1]+".asm"),StandardCharsets.UTF_8)) {
      InstructionIterator it=currentProgram.getListing().getInstructions(f.getBody(),true);
      while(it.hasNext()){Instruction ins=it.next();asm.println(ins.getAddress()+"  "+ins);}
     }
     DecompileResults result=decompiler.decompileFunction(f,45,monitor);
     report.println(seed[1]+" completed="+result.decompileCompleted()+" error="+result.getErrorMessage());report.flush();
     if(result.decompileCompleted()&&result.getDecompiledFunction()!=null)
      try(PrintWriter c=new PrintWriter(new File(out,seed[1]+".c"),StandardCharsets.UTF_8)){c.print(result.getDecompiledFunction().getC());}
    }
   } finally {decompiler.dispose();}
  }
 }
}
