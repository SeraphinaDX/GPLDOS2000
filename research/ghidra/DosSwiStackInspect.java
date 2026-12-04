// SPDX-License-Identifier: GPL-3.0-only
// Apply an explicit zero-stack-shift prototype to one authored INT experiment.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.data.*;
import ghidra.program.model.pcode.HighFunctionDBUtil;
import java.io.*;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;

public class DosSwiStackInspect extends GhidraScript {
 public void run() throws Exception {
  String[] args=getScriptArgs();File out=new File(args[0]);out.mkdirs();
  for(String name:new String[]{"CS","DS","SS","ES"})
   currentProgram.getProgramContext().setValue(currentProgram.getRegister(name),currentProgram.getMinAddress(),currentProgram.getMaxAddress(),BigInteger.valueOf(name.equals("ES")?0x240:0x1000));
  Address entry=toAddr("1000:"+args[1]),site=toAddr("1000:"+args[2]);
  disassemble(entry);Function f=getFunctionAt(entry);if(f==null)f=createFunction(entry,"sample");analyzeChanges(currentProgram);
  if(f==null || !f.getBody().contains(site))throw new Exception("Experiment site outside sample function");
  Instruction instruction=getInstructionAt(site);byte[] bytes=instruction.getBytes();
  if(bytes.length!=2 || (bytes[0]&255)!=0xcd || (bytes[1]&255)!=0x2f)throw new Exception("Expected authored INT2F site");
  if(currentProgram.getCompilerSpec().getCallingConvention("__dos_interrupt")==null)throw new Exception("Experimental interrupt prototype unavailable");
  FunctionDefinitionDataType signature=new FunctionDefinitionDataType("returning_interrupt_register_call",currentProgram.getDataTypeManager());
  signature.setCallingConvention("__dos_interrupt");signature.setReturnType(UnsignedShortDataType.dataType);
  String[] registers={"AX","BX","CX","DX","SI","DI","BP","DS","ES"};
  ParameterDefinition[] parameters=new ParameterDefinition[registers.length];
  for(int i=0;i<registers.length;i++)parameters[i]=new ParameterDefinitionImpl(registers[i].toLowerCase()+"_input",UnsignedShortDataType.dataType,null);
  signature.setArguments(parameters);
  HighFunctionDBUtil.writeOverride(f,site,signature);
  DecompInterface decompiler=new DecompInterface();decompiler.openProgram(currentProgram);
  try {
   DecompileResults result=decompiler.decompileFunction(f,45,monitor);
   try(PrintWriter report=new PrintWriter(new File(out,"result.txt"),StandardCharsets.UTF_8)) {
    report.println("Prototype="+signature.getCallingConventionName()+"; authored INT site="+site);
    report.println("Completed="+result.decompileCompleted()+"; error="+result.getErrorMessage());
   }
   if(!result.decompileCompleted() || result.getDecompiledFunction()==null)throw new Exception("Experiment decompilation failed");
   try(PrintWriter c=new PrintWriter(new File(out,"sample.c"),StandardCharsets.UTF_8)){c.print(result.getDecompiledFunction().getC());}
  } finally {decompiler.dispose();}
 }
}
