// SPDX-License-Identifier: GPL-3.0-only
// Research experiment: explicit CF output for runtime-verified write wrapper.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.data.*;
import ghidra.program.model.symbol.SourceType;
import ghidra.program.model.symbol.RefType;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.address.*;
import java.io.*;
import java.nio.file.*;
public class DosCarryPrototype extends GhidraScript {
 public void run() throws Exception {
  File out=new File(getScriptArgs()[0]);out.mkdirs();
  Function wrapper=getFunctionAt(toAddr("11f3:3be1"));
  wrapper.setCustomVariableStorage(true);
  wrapper.setReturn(BooleanDataType.dataType,new VariableStorage(currentProgram,currentProgram.getRegister("CF")),SourceType.USER_DEFINED);
  if(getScriptArgs().length>1 && getScriptArgs()[1].equals("registers")) {
   String[] names={"drive_AL","buffer_BX","count_CX","sector_DX","buffer_segment_DS"};
   String[] regs={"AL","BX","CX","DX","DS"};
   Variable[] params=new Variable[regs.length];
   for(int i=0;i<regs.length;i++)params[i]=new ParameterImpl(names[i],i==0?ByteDataType.dataType:WordDataType.dataType,currentProgram.getRegister(regs[i]),currentProgram,SourceType.USER_DEFINED);
   wrapper.replaceParameters(Function.FunctionUpdateType.CUSTOM_STORAGE,true,SourceType.USER_DEFINED,params);
   currentProgram.getProgramContext().remove(toAddr("11f3:3be1"),toAddr("11f3:3c18"),currentProgram.getRegister("DS"));
   Function loop=getFunctionAt(toAddr("11f3:3523"));
   loop.setCustomVariableStorage(true);
   loop.setReturn(BooleanDataType.dataType,new VariableStorage(currentProgram,currentProgram.getRegister("CF")),SourceType.USER_DEFINED);
  }
  if(getScriptArgs().length>2 && getScriptArgs()[2].equals("int26")) {
   Address target=toAddr("3000:0000");
   currentProgram.getMemory().createUninitializedBlock("ANALYSIS_DOS_CONTRACT",target,16,false);
   Function dos=currentProgram.getFunctionManager().createFunction("DOS_INT26_CONTRACT",target,new AddressSet(target,target),SourceType.USER_DEFINED);
   dos.setCustomVariableStorage(true);
   dos.setReturn(BooleanDataType.dataType,new VariableStorage(currentProgram,currentProgram.getRegister("CF")),SourceType.USER_DEFINED);
   String[] names={"drive_AL","packet_BX","extended_CX","packet_segment_DS"};
   String[] regs={"AL","BX","CX","DS"};Variable[] params=new Variable[regs.length];
   for(int i=0;i<regs.length;i++)params[i]=new ParameterImpl(names[i],i==0?ByteDataType.dataType:WordDataType.dataType,currentProgram.getRegister(regs[i]),currentProgram,SourceType.USER_DEFINED);
   dos.replaceParameters(Function.FunctionUpdateType.CUSTOM_STORAGE,true,SourceType.USER_DEFINED,params);
   Reference ref=currentProgram.getReferenceManager().addMemoryReference(toAddr("11f3:3c0d"),target,RefType.CALL_OVERRIDE_UNCONDITIONAL,SourceType.USER_DEFINED,Reference.MNEMONIC);
   currentProgram.getReferenceManager().setPrimary(ref,true);
   if(getScriptArgs().length>3 && getScriptArgs()[3].equals("ax")) {
    StructureDataType result=new StructureDataType("DOSWriteResult",0);
    result.add(WordDataType.dataType,"ax",null);
    result.add(BooleanDataType.dataType,"carry",null);
    VariableStorage outputs=new VariableStorage(currentProgram,currentProgram.getRegister("CF"),currentProgram.getRegister("AX"));
    for(Function f:new Function[]{dos,wrapper,getFunctionAt(toAddr("11f3:3523"))}) {
     f.setCustomVariableStorage(true);f.setReturn(result,outputs,SourceType.USER_DEFINED);
    }
   }
  }
  DecompInterface dec=new DecompInterface();dec.openProgram(currentProgram);
  try(PrintWriter log=new PrintWriter(new File(out,"summary.txt"))) {
   log.println("Research-only custom CF output at3BE1, supported by controlled QEMU cases. Interrupt implementation is still opaque; no complete FLAGS correction claimed.");
   log.println(wrapper.getPrototypeString(true,true));
   for(String entry:new String[]{"3be1","3523"}) {
    Function f=getFunctionAt(toAddr("11f3:"+entry));DecompileResults r=dec.decompileFunction(f,45,monitor);
    log.println(entry+" completed="+r.decompileCompleted()+" error="+r.getErrorMessage());
    if(r.decompileCompleted())Files.writeString(new File(out,entry+".c").toPath(),r.getDecompiledFunction().getC());
   }
  } finally {dec.dispose();}
 }
}
