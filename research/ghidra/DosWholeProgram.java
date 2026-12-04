// SPDX-License-Identifier: GPL-3.0-only
// Original analysis script. Exported vendor pseudocode is research material.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.math.BigInteger;
import java.util.*;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.program.model.symbol.RefType;
import ghidra.program.model.symbol.SourceType;
import ghidra.program.model.pcode.JumpTable;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.data.*;
import ghidra.program.model.pcode.HighFunctionDBUtil;

public class DosWholeProgram extends GhidraScript {
 String csv(String value) {return "\""+value.replace("\"","\"\"").replace("\n"," ").replace("\r"," ")+"\"";}
 public void run() throws Exception {
  String[] args=getScriptArgs(); File out=new File(args[0]);out.mkdirs();
  int cs=Integer.parseInt(args[1],16),end=Integer.parseInt(args[3],16);
  Integer ds=args[2].equals("-")?null:Integer.parseInt(args[2],16);
  Address origin=toAddr(args[1]+":0000");
  Address start=toAddr(args[1]+":"+(args.length>9?args[9]:"0000")),limit=toAddr(args[1]+":"+Integer.toHexString(end-1));
  if(args.length>5 && !args[5].equals("-")) {
   File data=new File(args[5]);
   String dataSegment=ds==null?(args.length>10?args[10]:"-"):args[2];
   if(dataSegment.equals("-"))throw new Exception("Unknown initial DS requires an explicit data-image segment");
   try(InputStream stream=new FileInputStream(data)) {
    currentProgram.getMemory().createInitializedBlock("FORMAT_DATA",toAddr(dataSegment+":0000"),stream,data.length(),monitor,false).setExecute(false);
   }
  }
  currentProgram.getMemory().getBlock(start).setExecute(true);
  AddressSet code=new AddressSet(start,limit);
  currentProgram.getProgramContext().setValue(currentProgram.getRegister("CS"),start,limit,BigInteger.valueOf(cs));
  if(ds!=null)currentProgram.getProgramContext().setValue(currentProgram.getRegister("DS"),start,limit,BigInteger.valueOf(ds));
  if(args.length>10 && !args[10].equals("-")) {
   Address dataStart=toAddr((ds==null?args[10]:args[2])+":0000");
   Address dataEnd=currentProgram.getMemory().getBlock(dataStart).getEnd();
   currentProgram.getProgramContext().setValue(currentProgram.getRegister("CS"),dataStart,dataEnd,new BigInteger(args[10],16));
  }
  if(args.length>7 && !args[7].equals("-")) {
   Properties context=new Properties();try(InputStream stream=new FileInputStream(args[7])){context.load(stream);}
   for(String reg:context.stringPropertyNames())currentProgram.getProgramContext().setValue(currentProgram.getRegister(reg),currentProgram.getMinAddress(),currentProgram.getMaxAddress(),new BigInteger(context.getProperty(reg),16));
  }
  if(args.length>6 && !args[6].equals("-"))for(String line:Files.readAllLines(new File(args[6]).toPath(),StandardCharsets.UTF_8))if(!line.trim().isEmpty()) {
   Address a=toAddr(args[1]+":"+line.trim());
   new DisassembleCommand(a,new AddressSet(a,a.add(1)),false).applyTo(currentProgram,monitor);
   Instruction ins=getInstructionAt(a);
   if(ins==null)throw new Exception("Cannot decode declared process exit at "+a);
   ins.setFlowOverride(FlowOverride.CALL_RETURN);
  }
  TreeSet<Long> seeds=new TreeSet<>();
  for(String line:Files.readAllLines(new File(args[4]).toPath(),StandardCharsets.UTF_8))if(!line.trim().isEmpty())seeds.add(Long.parseLong(line.trim(),16));
  HashSet<Long> attempted=new HashSet<>(); int pass=0;
  Map<Address,ArrayList<Address>> switches=new LinkedHashMap<>();
  // Explicit, evidence-backed indirect call edges. Never infer targets from
  // arbitrary pointer-looking words or silently replace existing flow edges.
  if(args.length>8 && !args[8].equals("-")) {
   for(String line:Files.readAllLines(new File(args[8]).toPath(),StandardCharsets.UTF_8)) {
    if(line.trim().isEmpty() || line.startsWith("#"))continue;
    String[] fields=line.trim().split("\\s+");
    Address site=toAddr(args[1]+":"+fields[0]);
    Address target=toAddr(fields[1].contains(":")?fields[1]:args[1]+":"+fields[1]);
    disassemble(site);
    Instruction ins=getInstructionAt(site);
    boolean switchCase=fields.length>2 && fields[2].equals("switch");
    boolean jump=switchCase || fields.length>2 && fields[2].equals("jump");
    if(ins==null || !(jump?ins.getFlowType().isJump():ins.getFlowType().isCall()) || !ins.getFlowType().isComputed())
     throw new Exception("Declared indirect edge does not match instruction: "+site);
    boolean external=fields.length>3 && fields[3].equals("external");
    if(!code.contains(target) && !external)throw new Exception("Call target outside captured code without explicit external declaration: "+target);
    currentProgram.getReferenceManager().addMemoryReference(site,target,jump?RefType.COMPUTED_JUMP:RefType.COMPUTED_CALL,SourceType.USER_DEFINED,0);
    if(switchCase)switches.computeIfAbsent(site,key->new ArrayList<>()).add(target);
    if(!jump && code.contains(target))seeds.add(target.subtract(origin));
   }
  }
  try(PrintWriter progress=new PrintWriter(new File(out,"discovery.log"),StandardCharsets.UTF_8)) {
   while(pass++<32 && !monitor.isCancelled()) {
    int added=0;
    for(long ip:new ArrayList<Long>(seeds)) {
     if(!attempted.add(ip))continue;
     Address a=toAddr(args[1]+":"+Long.toHexString(ip));
     if(!code.contains(a)) {progress.println("Outside candidate code bound: "+a);continue;}
     disassemble(a);
     if(getFunctionAt(a)==null) {
      Function containing=getFunctionContaining(a);
      if(containing==null) {Function f=createFunction(a,"format_"+Long.toHexString(ip));if(f!=null)added++;}
      else progress.println("Seed inside existing function: "+a+" in "+containing.getEntryPoint());
     }
    }
    analyzeChanges(currentProgram);
    InstructionIterator instructions=currentProgram.getListing().getInstructions(code,true);
    int before=seeds.size();
    while(instructions.hasNext()) {
     Instruction ins=instructions.next();
     if(!ins.getFlowType().isCall())continue;
     for(Address target:ins.getFlows())if(code.contains(target))seeds.add(target.subtract(origin));
    }
    progress.println("Pass="+pass+" created="+added+" seeds="+seeds.size()+" attempted="+attempted.size());progress.flush();
    if(before==seeds.size())break;
   }
  }
  try(PrintWriter corrections=new PrintWriter(new File(out,"boundary-corrections.log"),StandardCharsets.UTF_8)) {
   if(args.length>11 && !args[11].equals("-")) {
    for(String line:Files.readAllLines(new File(args[11]).toPath(),StandardCharsets.UTF_8)) {
     if(line.trim().isEmpty() || line.startsWith("#"))continue;
     String[] fields=line.trim().split("\\s+");
     Function owner=getFunctionAt(toAddr(args[1]+":"+fields[0]));
     Address childAddress=toAddr(args[1]+":"+fields[1]);
     Address branch=toAddr(args[1]+":"+fields[2]);
     Function child=getFunctionAt(childAddress);
     Instruction ins=getInstructionAt(branch);
     if(owner==null || child==null || ins==null || !owner.getBody().contains(branch))
      throw new Exception("Invalid declared same-frame jump block: "+line);
     byte[] raw=ins.getBytes();
     if(raw.length!=3 || (raw[0]&255)!=0xe9)throw new Exception("Declared same-frame edge is not a near E9 jump: "+line);
     int displacement=(short)((raw[1]&255)|((raw[2]&255)<<8));
     long actual=(branch.subtract(origin)+3+displacement)&0xffff;
     if(!toAddr(args[1]+":"+Long.toHexString(actual)).equals(childAddress))throw new Exception("Raw jump target mismatch: "+line);
     // The shared-return analyzer can turn a real E9 jump into a synthetic
     // CALL_RETURN edge. Restore the byte-backed jump before validating the
     // incoming references and merging the same-frame dispatch block.
     FlowOverride previous=ins.getFlowOverride();ins.setFlowOverride(FlowOverride.NONE);
     for(ghidra.program.model.symbol.Reference ref:currentProgram.getReferenceManager().getReferencesFrom(branch))
      if(ref.getReferenceType().isFlow() && ref.getToAddress().equals(childAddress))currentProgram.getReferenceManager().delete(ref);
     ins.addOperandReference(0,childAddress,RefType.UNCONDITIONAL_JUMP,SourceType.USER_DEFINED);
     boolean reaches=false;
     for(Address target:ins.getFlows())if(target.equals(childAddress))reaches=true;
     if(!reaches)throw new Exception("Declared owner branch does not reach block: "+line);
     int incoming=0;
     for(ghidra.program.model.symbol.Reference ref:currentProgram.getReferenceManager().getReferencesTo(childAddress)) {
      if(!ref.getReferenceType().isFlow())continue;
      if(!ref.getReferenceType().isJump() || !owner.getBody().contains(ref.getFromAddress()))
       throw new Exception("Block has incoming flow outside declared owner: "+ref);
      incoming++;
     }
     if(incoming==0)throw new Exception("No verified incoming jump for "+line);
     AddressSet merged=new AddressSet(owner.getBody());merged.add(child.getBody());
     corrections.println("Merge "+childAddress+" into "+owner.getEntryPoint()+" via byte-verified E9 at "+branch+"; previous flow override="+previous+"; verified incoming jumps="+incoming);
     currentProgram.getFunctionManager().removeFunction(childAddress);
     owner.setBody(merged);
    }
   }
   for(Map.Entry<Address,ArrayList<Address>> entry:switches.entrySet()) {
    Function owner=getFunctionContaining(entry.getKey());
    if(owner==null)throw new Exception("Declared switch has no function owner: "+entry.getKey());
    JumpTable table=new JumpTable(entry.getKey(),entry.getValue(),true,0);
    table.writeOverride(owner);
    CreateFunctionCmd.fixupFunctionBody(currentProgram,owner,monitor);
    corrections.println("Explicit switch destinations="+entry.getValue().size()+" at "+entry.getKey()+" in "+owner.getEntryPoint()+"; resulting body bytes="+owner.getBody().getNumAddresses());
   }
  }
  if(args.length>12 && args[12].equals("returning-swi")) {
   ghidra.program.model.lang.PrototypeModel model=currentProgram.getCompilerSpec().getCallingConvention("__dos_interrupt");
   if(model==null || model.getStackshift()!=0 || model.getExtrapop()!=0)throw new Exception("Validated zero-stack-shift interrupt model unavailable");
   FunctionDefinitionDataType signature=new FunctionDefinitionDataType("returning_interrupt_register_call",currentProgram.getDataTypeManager());
   signature.setCallingConvention("__dos_interrupt");signature.setReturnType(UnsignedShortDataType.dataType);
   String[] registers={"AX","BX","CX","DX","SI","DI","BP","DS","ES"};
   ParameterDefinition[] parameters=new ParameterDefinition[registers.length];
   for(int i=0;i<registers.length;i++)parameters[i]=new ParameterDefinitionImpl(registers[i].toLowerCase()+"_input",UnsignedShortDataType.dataType,null);
   signature.setArguments(parameters);
   try(PrintWriter effects=new PrintWriter(new File(out,"interrupt-prototypes.csv"),StandardCharsets.UTF_8)) {
    effects.println("site,vector,function,status");
    InstructionIterator iterator=currentProgram.getListing().getInstructions(code,true);
    while(iterator.hasNext()) {
     Instruction ins=iterator.next();byte[] bytes=ins.getBytes();
     if(bytes.length!=2 || (bytes[0]&255)!=0xcd)continue;
     int vector=bytes[1]&255;Function owner=getFunctionContaining(ins.getAddress());
     String status;
     if(vector!=0x10 && vector!=0x16 && vector!=0x21 && vector!=0x2f)status="unsupported vector; no override";
     else if(owner==null)status="no function owner; no override";
     else if(ins.getFallThrough()==null)status="nonreturning flow; no override";
     else {HighFunctionDBUtil.writeOverride(owner,ins.getAddress(),signature);status="zero-stack-shift returning-call prototype";}
     effects.println(csv(ins.getAddress().toString())+","+vector+","+csv(owner==null?"":owner.getEntryPoint().toString())+","+csv(status));
    }
   }
  }
  if(args.length>13 && (args[13].equals("environment-registers") || args[13].equals("environment-directory-registers") || args[13].equals("environment-directory-copy-registers") || args[13].equals("kernel-character-registers") || args[13].equals("kernel-delay-registers") || args[13].equals("command-message-registers") || args[13].equals("kernel-character-frame-registers"))) {
   if(!currentProgram.getLanguageID().toString().equals("x86:LE:16:CapturedDOSFlags"))throw new Exception("Register contracts require the validated unknown-DF profile");
   StructureDataType tuple=new StructureDataType("dos_register_result",0);
   for(String name:new String[]{"segment","offset","count","ax","bx","dx","si","bp","ds"})tuple.add(UnsignedShortDataType.dataType,name,null);
   for(String name:new String[]{"carry","zero","direction"})tuple.add(BooleanDataType.dataType,name,null);
   String[] pieces={"DF","ZF","CF","DS","BP","SI","DX","BX","AX","CX","DI","ES"};
   ghidra.program.model.lang.Register[] registers=new ghidra.program.model.lang.Register[pieces.length];
   for(int i=0;i<pieces.length;i++)registers[i]=currentProgram.getRegister(pieces[i]);
   VariableStorage storage=new VariableStorage(currentProgram,registers);
   if(tuple.getLength()!=21 || storage.size()!=21)throw new Exception("Register result layout mismatch");
   try(PrintWriter contracts=new PrintWriter(new File(out,"register-contracts.csv"),StandardCharsets.UTF_8)) {
    contracts.println("entry,return_storage,input_storage");
    List<Integer> helperOffsets=new ArrayList<>(Arrays.asList(0x25db,0x25e0,0x25e3,0x25eb,0x2630,0x2687,0x268b,0x2693,0x26bd));
    if(args[13].equals("command-message-registers"))helperOffsets=new ArrayList<>(Arrays.asList(0x1101));
    else if(args[13].equals("kernel-delay-registers"))helperOffsets=new ArrayList<>(Arrays.asList(0x120d));
    else if(args[13].equals("kernel-character-registers") || args[13].equals("kernel-character-frame-registers"))helperOffsets=new ArrayList<>(Arrays.asList(0x8bf4,0x8c2c));
    if(args[13].equals("kernel-character-frame-registers"))helperOffsets.add(0x4178);
    else if(args[13].equals("environment-directory-registers") || args[13].equals("environment-directory-copy-registers"))helperOffsets.addAll(Arrays.asList(0x15fa,0x15ff,0x1628,0x16a2,0x16af,0x16d5,0x16ec,0x1788,0x1f8a));
    if(args[13].equals("environment-directory-copy-registers"))helperOffsets.addAll(Arrays.asList(0x4331,0x4378,0x438b,0x47e9));
    for(int offset:helperOffsets) {
     Function function=getFunctionAt(toAddr(args[1]+":"+Integer.toHexString(offset)));
     if(function==null)throw new Exception("Environment helper entry missing: "+Integer.toHexString(offset));
     List<Parameter> parameters=new ArrayList<>();
     for(String name:new String[]{"AX","BX","CX","DX","SI","DI","BP","DS","ES"})parameters.add(new ParameterImpl(name.toLowerCase()+"_input",UnsignedShortDataType.dataType,currentProgram.getRegister(name),currentProgram));
     for(String name:new String[]{"CF","ZF","DF"})parameters.add(new ParameterImpl(name.toLowerCase()+"_input",BooleanDataType.dataType,currentProgram.getRegister(name),currentProgram));
     ReturnParameterImpl result=new ReturnParameterImpl(tuple,storage,currentProgram);
     function.updateFunction((args[13].equals("kernel-delay-registers") || args[13].equals("command-message-registers"))?"__cdecl16far":"__cdecl16near",result,parameters,Function.FunctionUpdateType.CUSTOM_STORAGE,true,SourceType.USER_DEFINED);
     StringBuilder inputs=new StringBuilder();for(Parameter parameter:function.getParameters())inputs.append(parameter.getName()).append('=').append(parameter.getVariableStorage()).append(';');
     contracts.println(csv(function.getEntryPoint().toString())+","+csv(function.getReturn().getVariableStorage().toString())+","+csv(inputs.toString()));
    }
   }
  }
  if(args.length>14 && args[14].equals("comparator-registers")) {
   if(currentProgram.getCompilerSpec().getCallingConvention("__dos_register_state")==null)throw new Exception("Comparator compiler model unavailable");
   StructureDataType tuple=new StructureDataType("dos_comparator_result",0);
   for(String name:new String[]{"offset","count","ax","dx","si"})tuple.add(UnsignedShortDataType.dataType,name,null);
   for(String name:new String[]{"carry","zero","direction"})tuple.add(BooleanDataType.dataType,name,null);
   String[] pieces={"DF","ZF","CF","SI","DX","AX","CX","DI"};
   ghidra.program.model.lang.Register[] registers=new ghidra.program.model.lang.Register[pieces.length];
   for(int n=0;n<pieces.length;n++)registers[n]=currentProgram.getRegister(pieces[n]);
   VariableStorage storage=new VariableStorage(currentProgram,registers);
   if(storage.size()!=13 || tuple.getLength()!=13)throw new Exception("Comparator layout mismatch");
   String[] inputs={"AX","BX","CX","DX","SI","DI","BP","DS","ES","CF","ZF","DF"};
   FunctionDefinitionDataType signature=new FunctionDefinitionDataType("indirect_comparator_state",currentProgram.getDataTypeManager());
   signature.setCallingConvention("__dos_register_state");signature.setReturnType(tuple);
   ParameterDefinition[] definitions=new ParameterDefinition[inputs.length];
   for(int n=0;n<inputs.length;n++)definitions[n]=new ParameterDefinitionImpl(inputs[n].toLowerCase()+"_input",n<9?UnsignedShortDataType.dataType:BooleanDataType.dataType,null);
   signature.setArguments(definitions);
   try(PrintWriter report=new PrintWriter(new File(out,"comparator-contracts.csv"),StandardCharsets.UTF_8)) {
    report.println("kind,address,storage");
    for(int offset:new int[]{0x1454,0x1486,0x1495,0x14d4,0x14e7,0x14fa}) {
     Function f=getFunctionAt(toAddr(args[1]+":"+Integer.toHexString(offset)));if(f==null)throw new Exception("Comparator function missing");
     List<Parameter> parameters=new ArrayList<>();
     for(int n=0;n<inputs.length;n++)parameters.add(new ParameterImpl(inputs[n].toLowerCase()+"_input",n<9?UnsignedShortDataType.dataType:BooleanDataType.dataType,currentProgram.getRegister(inputs[n]),currentProgram));
     f.updateFunction("__dos_register_state",new ReturnParameterImpl(tuple,storage,currentProgram),parameters,Function.FunctionUpdateType.CUSTOM_STORAGE,true,SourceType.USER_DEFINED);
     report.println("function,"+f.getEntryPoint()+","+csv(storage.toString()));
    }
    for(int offset:new int[]{0x146e,0x1474}) {
     Address site=toAddr(args[1]+":"+Integer.toHexString(offset));Instruction ins=getInstructionAt(site);
     if(ins==null || !ins.toString().equals("CALL AX"))throw new Exception("Comparator call mismatch");
     HighFunctionDBUtil.writeOverride(getFunctionContaining(site),site,signature);
     report.println("indirect-call,"+site+","+csv(storage.toString()));
    }
   }
  }
  AddressSet covered=new AddressSet();int total=0,success=0,failed=0;
  File functions=new File(out,"functions");functions.mkdirs();
  if(args.length>15 && args[15].equals("callback-exit-bodies")) {
   Function helper=getFunctionAt(toAddr(args[1]+":1167"));
   if(helper==null)throw new Exception("Callback helper missing");
   helper.setNoReturn(false);
   try(PrintWriter fixed=new PrintWriter(new File(out,"callback-exit-bodies.csv"),StandardCharsets.UTF_8)) {
    fixed.println("owner,call,exit_start,exit_end");
    int[][] exits={{0x10e8,0x10f4,0x10f7,0x10fb},{0x10fc,0x1108,0x110b,0x110f},{0x1110,0x1112,0x1115,0x1115}};
    for(int[] row:exits) {
     Function owner=getFunctionAt(toAddr(args[1]+":"+Integer.toHexString(row[0])));
     Instruction call=getInstructionAt(toAddr(args[1]+":"+Integer.toHexString(row[1])));
     if(owner==null || call==null || !call.getFlowType().isCall() || call.getLength()!=3)throw new Exception("Callback exit owner/call mismatch");
     call.setFallThrough(call.getAddress().add(3));
     Address lo=toAddr(args[1]+":"+Integer.toHexString(row[2])),hi=toAddr(args[1]+":"+Integer.toHexString(row[3]));
     disassemble(lo);
     AddressSet body=new AddressSet(owner.getBody());body.add(lo,hi);owner.setBody(body);
     fixed.println(owner.getEntryPoint()+","+call.getAddress()+","+lo+","+hi);
    }
   }
  }
  DecompInterface decompiler=new DecompInterface();decompiler.openProgram(currentProgram);
  try(PrintWriter inventory=new PrintWriter(new File(out,"functions.csv"),StandardCharsets.UTF_8);
      PrintWriter combined=new PrintWriter(new File(out,"format-recovered.c"),StandardCharsets.UTF_8);
      PrintWriter asm=new PrintWriter(new File(out,"listing.asm"),StandardCharsets.UTF_8);
      PrintWriter indirect=new PrintWriter(new File(out,"indirect-flows.csv"),StandardCharsets.UTF_8)) {
   combined.println("/* Recovered PC DOS pseudocode: research only, not original implementation source. */");
   inventory.println("entry,name,body_bytes,decompiled,error");indirect.println("address,function,instruction,resolved_flow_count");
   FunctionIterator it=currentProgram.getFunctionManager().getFunctions(true);
   while(it.hasNext()&&!monitor.isCancelled()) {
    Function f=it.next();if(!code.contains(f.getEntryPoint()))continue;
    total++;covered.add(f.getBody().intersect(code));
    DecompileResults r=decompiler.decompileFunction(f,45,monitor);
    boolean ok=r.decompileCompleted()&&r.getDecompiledFunction()!=null;
    if(ok) {
     String text=r.getDecompiledFunction().getC();
     File path=new File(functions,f.getEntryPoint().toString().replace(':','_')+".c");
     Files.writeString(path.toPath(),text,StandardCharsets.UTF_8);
     combined.println("\n/* Entry "+f.getEntryPoint()+" name "+f.getName()+" */\n"+text);success++;
    } else failed++;
    inventory.println(csv(f.getEntryPoint().toString())+","+csv(f.getName())+","+f.getBody().getNumAddresses()+","+ok+","+csv(r.getErrorMessage()));inventory.flush();combined.flush();
   }
   InstructionIterator instructions=currentProgram.getListing().getInstructions(code,true);
   while(instructions.hasNext()) {
    Instruction ins=instructions.next();asm.println(ins.getAddress()+"  "+ins);
    if(ins.getFlowType().isComputed()&&(ins.getFlowType().isCall()||ins.getFlowType().isJump())) {
     Function f=getFunctionContaining(ins.getAddress());
     indirect.println(csv(ins.getAddress().toString())+","+csv(f==null?"":f.getEntryPoint().toString())+","+csv(ins.toString())+","+ins.getFlows().length);
    }
   }
  } finally {decompiler.dispose();}
  AddressSet gaps=code.subtract(covered);
  try(PrintWriter unknown=new PrintWriter(new File(out,"unclassified-ranges.csv"),StandardCharsets.UTF_8)) {
   unknown.println("start,end,bytes");AddressRangeIterator ranges=gaps.getAddressRanges();
   while(ranges.hasNext()){AddressRange range=ranges.next();unknown.println(csv(range.getMinAddress().toString())+","+csv(range.getMaxAddress().toString())+","+range.getLength());}
  }
  try(PrintWriter summary=new PrintWriter(new File(out,"summary.txt"),StandardCharsets.UTF_8)) {
   summary.println("Functions="+total+" decompiled="+success+" failed="+failed);
   summary.println("CandidateCodeBytes="+code.getNumAddresses()+" functionBodyBytes="+covered.getNumAddresses()+" unclassifiedBytes="+gaps.getNumAddresses());
   summary.println("Candidate code end is provisional, based on relocated decoder start. Unclassified ranges may contain data or unrecovered code. Indirect flows require review. This pass does not prove complete program recovery or runtime equivalence.");
  }
 }
}
