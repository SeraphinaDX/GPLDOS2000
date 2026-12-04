// SPDX-License-Identifier: GPL-3.0-only
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.data.*;
import ghidra.program.model.symbol.SourceType;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.math.BigInteger;
import java.util.*;
public class DosTupleLoopInspect extends GhidraScript {
 public void run() throws Exception {
  String[] args=getScriptArgs();File out=new File(args[0]);out.mkdirs();
  for(String r:new String[]{"CS","SS"})currentProgram.getProgramContext().setValue(currentProgram.getRegister(r),currentProgram.getMinAddress(),currentProgram.getMaxAddress(),BigInteger.valueOf(0x1000));
  List<Function> functions=new ArrayList<>();
  for(int n=1;n<args.length;n++){String[] entry=args[n].split("=");disassemble(toAddr("1000:"+entry[1]));Function f=getFunctionAt(toAddr("1000:"+entry[1]));if(f==null)f=createFunction(toAddr("1000:"+entry[1]),entry[0]);f.setName(entry[0],SourceType.USER_DEFINED);functions.add(f);}
  analyzeChanges(currentProgram);
  StructureDataType tuple=new StructureDataType("register_result",0);
  for(String name:new String[]{"segment","offset","count","ax","bx","dx","si","bp","ds"})tuple.add(UnsignedShortDataType.dataType,name,null);
  for(String name:new String[]{"carry","zero","direction"})tuple.add(BooleanDataType.dataType,name,null);
  String[] pieces={"DF","ZF","CF","DS","BP","SI","DX","BX","AX","CX","DI","ES"};
  ghidra.program.model.lang.Register[] regs=new ghidra.program.model.lang.Register[pieces.length];for(int n=0;n<pieces.length;n++)regs[n]=currentProgram.getRegister(pieces[n]);
  VariableStorage storage=new VariableStorage(currentProgram,regs);
  for(Function f:functions){List<Parameter> inputs=new ArrayList<>();for(String r:new String[]{"AX","BX","CX","DX","SI","DI","BP","DS","ES"})inputs.add(new ParameterImpl(r.toLowerCase()+"_input",UnsignedShortDataType.dataType,currentProgram.getRegister(r),currentProgram));for(String r:new String[]{"CF","ZF","DF"})inputs.add(new ParameterImpl(r.toLowerCase()+"_input",BooleanDataType.dataType,currentProgram.getRegister(r),currentProgram));f.updateFunction("__cdecl16near",new ReturnParameterImpl(tuple,storage,currentProgram),inputs,Function.FunctionUpdateType.CUSTOM_STORAGE,true,SourceType.USER_DEFINED);}
  DecompInterface d=new DecompInterface();d.openProgram(currentProgram);
  try{for(Function f:functions){DecompileResults r=d.decompileFunction(f,60,monitor);if(!r.decompileCompleted())throw new Exception(r.getErrorMessage());try(PrintWriter p=new PrintWriter(new File(out,f.getName()+".c"),StandardCharsets.UTF_8)){p.print(r.getDecompiledFunction().getC());}}}finally{d.dispose();}
 }
}
