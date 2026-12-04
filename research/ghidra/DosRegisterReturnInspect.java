// SPDX-License-Identifier: GPL-3.0-only
// Test explicit ES:DI/CF/ZF outputs on an authored near-call routine.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.data.*;
import ghidra.program.model.symbol.SourceType;
import ghidra.program.model.pcode.HighFunctionDBUtil;
import java.io.*;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.*;

public class DosRegisterReturnInspect extends GhidraScript {
 public void run() throws Exception {
  String[] args=getScriptArgs();File out=new File(args[0]);out.mkdirs();boolean custom=args[3].equals("custom"),full=args[2].startsWith("full-"),preserve=args[2].endsWith("preserve"),extended=full||preserve||args[2].equals("extended");
  for(String name:new String[]{"CS","DS","SS"})
   if(!full || !name.equals("DS"))currentProgram.getProgramContext().setValue(currentProgram.getRegister(name),currentProgram.getMinAddress(),currentProgram.getMaxAddress(),BigInteger.valueOf(0x1000));
  Address caller=toAddr("1000:0100"),entry=toAddr("1000:"+args[1]);
  disassemble(caller);if(getFunctionAt(caller)==null)createFunction(caller,"authored_caller");
  disassemble(entry);Function f=getFunctionAt(entry);if(f==null)f=createFunction(entry,"synthetic_compare");
  analyzeChanges(currentProgram);f=getFunctionAt(entry);if(f==null)throw new Exception("Authored callee missing");
  f.setName("synthetic_compare",SourceType.USER_DEFINED);
  if(custom) {
   StructureDataType tuple=new StructureDataType("register_result",0);
   tuple.add(UnsignedShortDataType.dataType,"segment",null);tuple.add(UnsignedShortDataType.dataType,"offset",null);
   if(extended){tuple.add(UnsignedShortDataType.dataType,"count",null);tuple.add(UnsignedShortDataType.dataType,"ax",null);}
   if(full)for(String name:new String[]{"bx","dx","si","bp","ds"})tuple.add(UnsignedShortDataType.dataType,name,null);
   tuple.add(BooleanDataType.dataType,"carry",null);tuple.add(BooleanDataType.dataType,"zero",null);
   if(extended)tuple.add(BooleanDataType.dataType,"direction",null);
   String[] pieces=full?new String[]{"DF","ZF","CF","DS","BP","SI","DX","BX","AX","CX","DI","ES"}:extended?new String[]{"DF","ZF","CF","AX","CX","DI","ES"}:new String[]{"ZF","CF","DI","ES"};
   ghidra.program.model.lang.Register[] registers=new ghidra.program.model.lang.Register[pieces.length];
   for(int i=0;i<pieces.length;i++)registers[i]=currentProgram.getRegister(pieces[i]);
   VariableStorage storage=new VariableStorage(currentProgram,registers);
   if(tuple.getLength()!=(full?21:extended?11:6) || storage.size()!=tuple.getLength())throw new Exception("Unexpected register tuple size");
   ReturnParameterImpl result=new ReturnParameterImpl(tuple,storage,currentProgram);
   List<Parameter> parameters=new ArrayList<>(Arrays.asList(new ParameterImpl("left",UnsignedShortDataType.dataType,currentProgram.getRegister("AX"),currentProgram),new ParameterImpl("right",UnsignedShortDataType.dataType,currentProgram.getRegister("BX"),currentProgram)));
   if(preserve)for(String name:new String[]{"CF","ZF","DF"})parameters.add(new ParameterImpl(name.toLowerCase()+"_input",BooleanDataType.dataType,currentProgram.getRegister(name),currentProgram));
   f.updateFunction("__cdecl16near",result,parameters,Function.FunctionUpdateType.CUSTOM_STORAGE,true,SourceType.USER_DEFINED);
   if(args.length>4 && args[4].equals("indirect")) {
    FunctionDefinitionDataType signature=new FunctionDefinitionDataType("authored_indirect_state",currentProgram.getDataTypeManager());
    StructureDataType indirectTuple=new StructureDataType("comparator_result",0);
    for(String name:new String[]{"offset","count","ax","dx","si"})indirectTuple.add(UnsignedShortDataType.dataType,name,null);
    for(String name:new String[]{"carry","zero","direction"})indirectTuple.add(BooleanDataType.dataType,name,null);
    signature.setCallingConvention("__dos_register_state");signature.setReturnType(indirectTuple);
    String[] names={"AX","BX","CX","DX","SI","DI","BP","DS","ES","CF","ZF","DF"};
    ParameterDefinition[] inputs=new ParameterDefinition[names.length];
    for(int n=0;n<names.length;n++)inputs[n]=new ParameterDefinitionImpl(names[n].toLowerCase()+"_input",n<9?UnsignedShortDataType.dataType:BooleanDataType.dataType,null);
    signature.setArguments(inputs);
    int count=0;InstructionIterator instructions=currentProgram.getListing().getInstructions(getFunctionAt(caller).getBody(),true);
    while(instructions.hasNext()) {Instruction instruction=instructions.next();if(instruction.getFlowType().isCall() && instruction.getFlowType().isComputed()) {HighFunctionDBUtil.writeOverride(getFunctionAt(caller),instruction.getAddress(),signature);count++;}}
    if(count==0)throw new Exception("No authored indirect calls annotated");
    Files.writeString(new File(out,"indirect-overrides.txt").toPath(),"Calls="+count+"\n");
   }
   try(PrintWriter report=new PrintWriter(new File(out,"storage.txt"),StandardCharsets.UTF_8)) {
    report.println("Return="+f.getReturn().getVariableStorage()+" type="+f.getReturnType());
    for(Parameter parameter:f.getParameters())report.println(parameter.getName()+"="+parameter.getVariableStorage());
   }
  }
  DecompInterface decompiler=new DecompInterface();decompiler.openProgram(currentProgram);
  try {
   for(Function function:new Function[]{f,getFunctionAt(caller)}) {
    DecompileResults result=decompiler.decompileFunction(function,45,monitor);
    if(!result.decompileCompleted() || result.getDecompiledFunction()==null)throw new Exception("Export failed: "+function.getEntryPoint()+" "+result.getErrorMessage());
    try(PrintWriter c=new PrintWriter(new File(out,function==f?"callee.c":"caller.c"),StandardCharsets.UTF_8)){c.print(result.getDecompiledFunction().getC());}
   }
  } finally {decompiler.dispose();}
 }
}
