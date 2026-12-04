// SPDX-License-Identifier: GPL-3.0-only
// Research ABI annotations only; synthetic providers do not implement DOS.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.data.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.address.*;
import java.io.*;
import java.nio.file.*;
public class DosMediaCarryPrototype extends GhidraScript {
 public void run() throws Exception {
  File out=new File(getScriptArgs()[0]);out.mkdirs();
  Function query=getFunctionAt(toAddr("11f3:2cd2"));
  query.setCustomVariableStorage(true);
  query.setReturn(BooleanDataType.dataType,new VariableStorage(currentProgram,currentProgram.getRegister("CF")),SourceType.USER_DEFINED);
  query.replaceParameters(Function.FunctionUpdateType.CUSTOM_STORAGE,true,SourceType.USER_DEFINED,
   new ParameterImpl("drive_BX",WordDataType.dataType,currentProgram.getRegister("BX"),currentProgram,SourceType.USER_DEFINED));
  StructureDataType result=new StructureDataType("DOSDriveQueryResult",0);
  result.add(WordDataType.dataType,"ax",null);result.add(WordDataType.dataType,"dx",null);result.add(BooleanDataType.dataType,"carry",null);
  for(int i=0;i<2;i++) {
   Address target=toAddr(i==0?"3000:0000":"3000:0010");
   currentProgram.getMemory().createUninitializedBlock("MEDIA_QUERY_CONTRACT_"+i,target,16,false);
   Function dos=currentProgram.getFunctionManager().createFunction("DOS_DRIVE_QUERY_"+i,target,new AddressSet(target,target),SourceType.USER_DEFINED);
   dos.setCustomVariableStorage(true);
   dos.setReturn(result,new VariableStorage(currentProgram,currentProgram.getRegister("CF"),currentProgram.getRegister("DX"),currentProgram.getRegister("AX")),SourceType.USER_DEFINED);
   dos.replaceParameters(Function.FunctionUpdateType.CUSTOM_STORAGE,true,SourceType.USER_DEFINED,
    new ParameterImpl("function_AX",WordDataType.dataType,currentProgram.getRegister("AX"),currentProgram,SourceType.USER_DEFINED),
    new ParameterImpl("drive_BX",WordDataType.dataType,currentProgram.getRegister("BX"),currentProgram,SourceType.USER_DEFINED));
   Reference ref=currentProgram.getReferenceManager().addMemoryReference(toAddr(i==0?"11f3:2cd6":"11f3:2cdd"),target,RefType.CALL_OVERRIDE_UNCONDITIONAL,SourceType.USER_DEFINED,Reference.MNEMONIC);
   currentProgram.getReferenceManager().setPrimary(ref,true);
  }
  DecompInterface dec=new DecompInterface();dec.openProgram(currentProgram);
  try(PrintWriter log=new PrintWriter(new File(out,"summary.txt"))) {
   log.println("Research-only CF and DOS AX/DX/CF ABI annotations; native DOS behavior and other registers remain outside this experiment.");
   for(String entry:new String[]{"2cd2","2f3a"}) {
    Function f=getFunctionAt(toAddr("11f3:"+entry));DecompileResults r=dec.decompileFunction(f,45,monitor);
    log.println(entry+" completed="+r.decompileCompleted()+" error="+r.getErrorMessage());
    if(r.decompileCompleted())Files.writeString(new File(out,entry+".c").toPath(),r.getDecompiledFunction().getC());
   }
  } finally {dec.dispose();}
 }
}
