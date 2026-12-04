// SPDX-License-Identifier: GPL-3.0-only
// Export intermediate dataflow for research; never implementation source.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.pcode.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
public class DosHighPcodeInspect extends GhidraScript {
 String node(Varnode v) {
  if(v==null)return "void";
  String text=v.toString();
  if(v instanceof VarnodeAST)text+="#"+((VarnodeAST)v).getUniqueId();
  if(v instanceof VarnodeAST) {HighVariable high=((VarnodeAST)v).getHigh();if(high!=null)text+="{name="+high.getName()+",type="+high.getDataType().getName()+"}";}
  return text;
 }
 public void run() throws Exception {
  String[] args=getScriptArgs();File out=new File(args[0]);out.mkdirs();
  Function f=getFunctionAt(toAddr(args[1]));if(f==null)throw new Exception("Function missing");
  DecompInterface d=new DecompInterface();d.openProgram(currentProgram);
  try {
   DecompileResults r=d.decompileFunction(f,60,monitor);if(!r.decompileCompleted())throw new Exception(r.getErrorMessage());
   try(PrintWriter c=new PrintWriter(new File(out,"recovered.c"),StandardCharsets.UTF_8)){c.print(r.getDecompiledFunction().getC());}
   try(PrintWriter p=new PrintWriter(new File(out,"high-pcode.txt"),StandardCharsets.UTF_8)) {
    java.util.Iterator<PcodeOpAST> it=r.getHighFunction().getPcodeOps();
    java.util.List<java.util.Map<String,Object>> operations=new java.util.ArrayList<>();
    while(it.hasNext()) {PcodeOpAST op=it.next();
     java.util.Map<String,Object> item=new java.util.LinkedHashMap<>();item.put("sequence",op.getSeqnum().toString());item.put("address",op.getSeqnum().getTarget().toString());item.put("opcode",op.getMnemonic());item.put("output",node(op.getOutput()));java.util.List<String> inputs=new java.util.ArrayList<>();for(int n=0;n<op.getNumInputs();n++)inputs.add(node(op.getInput(n)));item.put("inputs",inputs);operations.add(item);p.print(op.getSeqnum()+" "+node(op.getOutput())+" = "+op.getMnemonic());for(int n=0;n<op.getNumInputs();n++)p.print(" | "+node(op.getInput(n)));p.println();}
    try(PrintWriter json=new PrintWriter(new File(out,"high-pcode.json"),StandardCharsets.UTF_8)){json.print(new com.google.gson.GsonBuilder().setPrettyPrinting().create().toJson(operations));}
   }
  } finally {d.dispose();}
 }
}
