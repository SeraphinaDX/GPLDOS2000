// SPDX-License-Identifier: GPL-3.0-only
// Compare original and zero-stack-shift models on authored returning interrupts.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.data.*;
import ghidra.program.model.pcode.HighFunctionDBUtil;
import java.io.*;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.*;

public class DosSwiMatrixInspect extends GhidraScript {
 public void run() throws Exception {
  String[] args=getScriptArgs();File out=new File(args[0]);out.mkdirs();
  boolean override=args[2].equals("override");
  for(String name:new String[]{"CS","DS","SS","ES"})
   currentProgram.getProgramContext().setValue(currentProgram.getRegister(name),currentProgram.getMinAddress(),currentProgram.getMaxAddress(),BigInteger.valueOf(name.equals("ES")?0x240:0x1000));
  List<String[]> cases=new ArrayList<>();
  for(String line:Files.readAllLines(new File(args[1]).toPath(),StandardCharsets.UTF_8)) {
   String[] fields=line.split(" ");cases.add(fields);Address entry=toAddr("1000:"+fields[1]);disassemble(entry);
   if(getFunctionAt(entry)==null)createFunction(entry,fields[0]);
  }
  analyzeChanges(currentProgram);
  FunctionDefinitionDataType signature=null;
  if(override) {
   if(currentProgram.getCompilerSpec().getCallingConvention("__dos_interrupt")==null)throw new Exception("Interrupt model unavailable");
   signature=new FunctionDefinitionDataType("returning_interrupt_register_call",currentProgram.getDataTypeManager());
   signature.setCallingConvention("__dos_interrupt");signature.setReturnType(UnsignedShortDataType.dataType);
   String[] registers={"AX","BX","CX","DX","SI","DI","BP","DS","ES"};
   ParameterDefinition[] parameters=new ParameterDefinition[registers.length];
   for(int i=0;i<registers.length;i++)parameters[i]=new ParameterDefinitionImpl(registers[i].toLowerCase()+"_input",UnsignedShortDataType.dataType,null);
   signature.setArguments(parameters);
  }
  for(String[] fields:cases) {
   Function f=getFunctionAt(toAddr("1000:"+fields[1]));Address site=toAddr("1000:"+fields[2]);
   Instruction instruction=getInstructionAt(site);byte[] raw=instruction.getBytes();
   if(f==null || !f.getBody().contains(site) || raw.length!=2 || (raw[0]&255)!=0xcd || (raw[1]&255)!=Integer.parseInt(fields[3],16))throw new Exception("Authored case mismatch: "+fields[0]);
   if(override)HighFunctionDBUtil.writeOverride(f,site,signature);
  }
  DecompInterface decompiler=new DecompInterface();decompiler.openProgram(currentProgram);
  try(PrintWriter report=new PrintWriter(new File(out,"results.csv"),StandardCharsets.UTF_8)) {
   report.println("name,completed,error");
   for(String[] fields:cases) {
    Function f=getFunctionAt(toAddr("1000:"+fields[1]));DecompileResults result=decompiler.decompileFunction(f,45,monitor);
    boolean ok=result.decompileCompleted()&&result.getDecompiledFunction()!=null;
    report.println(fields[0]+","+ok+",\""+result.getErrorMessage().replace("\"","\"\"")+"\"");
    if(!ok)throw new Exception("Case export failed: "+fields[0]);
    try(PrintWriter c=new PrintWriter(new File(out,fields[0]+".c"),StandardCharsets.UTF_8)){c.print(result.getDecompiledFunction().getC());}
   }
  } finally {decompiler.dispose();}
 }
}
