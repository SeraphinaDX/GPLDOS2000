// SPDX-License-Identifier: GPL-3.0-only
// Export selected runtime-backed PC DOS routines; output is recovered pseudocode,
// not original source. Names below are analyst hypotheses tied to dispatch evidence.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.lang.Register;
import java.io.*;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
public class PcDosKernelInspect extends GhidraScript {
 public void run() throws Exception {
  File out=new File(getScriptArgs()[0]);out.mkdirs();
  PrintWriter report=new PrintWriter(new File(out,"analysis.txt"),StandardCharsets.UTF_8);
  report.println("Language: "+currentProgram.getLanguageID());
  report.println("Measured runtime CS=0006, DOS data segment=00ee; SS is DOS-internal context, not the halted probe SS.");
  for(String name:new String[]{"CS","DS","SS"}) {
   Register reg=currentProgram.getRegister(name);
   try {currentProgram.getProgramContext().setValue(reg,currentProgram.getMinAddress(),currentProgram.getMaxAddress(),BigInteger.valueOf(name.equals("CS")?6:238));}
   catch(Exception ex){report.println("Context warning "+name+": "+ex);}
  }
  String[][] seeds={{"91eb","fat_entry_buffer_lookup_candidate"},{"9146","fat_entry_update_candidate"},{"7422","directory_buffer_mark_candidate"},{"742f","fat_read_copies_candidate"},{"881c","file_data_buffer_access_candidate"},{"6d79","sft_directory_buffer_access_candidate"},{"950f","buffer_lookup_or_replace_candidate"},{"94aa","buffer_list_begin_candidate"},{"94c3","buffer_list_reorder_candidate"},{"9696","buffer_write_copies_candidate"},{"966d","buffer_flush_one_candidate"},{"962b","buffer_flush_list_candidate"},{"4c75","int21_0d_disk_reset"},{"a31d","int21_68_commit"},{"3ffe","int21_dispatch_entry"}};
  if(getScriptArgs().length>1) {
   String[] entries=getScriptArgs()[1].split(","); seeds=new String[entries.length][2];
   for(int i=0;i<entries.length;i++)seeds[i]=entries[i].split(":",2);
  }
  for(String[] seed:seeds){Address a=toAddr("0006:"+seed[0]);disassemble(a);Function f=getFunctionAt(a);if(f==null)f=createFunction(a,seed[1]);else f.setName(seed[1],ghidra.program.model.symbol.SourceType.USER_DEFINED);report.println(seed[1]+" "+a+" function="+(f!=null));}
  analyzeChanges(currentProgram);
  DecompInterface di=new DecompInterface();di.openProgram(currentProgram);
  for(String[] seed:seeds){Address a=toAddr("0006:"+seed[0]);Function f=getFunctionAt(a);if(f==null)continue;
   try(PrintWriter asm=new PrintWriter(new File(out,seed[1]+".asm"),StandardCharsets.UTF_8)){
    InstructionIterator it=currentProgram.getListing().getInstructions(f.getBody(),true);
    while(it.hasNext()){Instruction ins=it.next();asm.println(ins.getAddress()+"  "+ins);}
   }
   for(ghidra.program.model.symbol.Reference ref:getReferencesTo(a)){report.println("xref "+seed[1]+" "+ref.getFromAddress()+" "+ref.getReferenceType());}
   DecompileResults result=di.decompileFunction(f,45,monitor);
   report.println(seed[1]+" completed="+result.decompileCompleted()+" error="+result.getErrorMessage());
   if(result.decompileCompleted()&&result.getDecompiledFunction()!=null){
    try(PrintWriter c=new PrintWriter(new File(out,seed[1]+".c"),StandardCharsets.UTF_8)){c.print(result.getDecompiledFunction().getC());}
   }
  }
  di.dispose();report.close();println("Exported targeted runtime-backed analysis to "+out);
 }
}
