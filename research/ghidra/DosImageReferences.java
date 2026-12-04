// SPDX-License-Identifier: GPL-3.0-only
// Export references for a whole-image coverage audit without changing discovery.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.scalar.Scalar;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

public class DosImageReferences extends GhidraScript {
 String q(String s){return "\""+s.replace("\"","\"\"").replace("\n"," ")+"\"";}
 public void run() throws Exception {
  String[] args=getScriptArgs();File out=new File(args[0]);out.mkdirs();AddressSet gaps=new AddressSet();
  for(String line:Files.readAllLines(new File(args[1]).toPath(),StandardCharsets.UTF_8)) {
   if(line.startsWith("start,"))continue;String[] parts=line.split(",");
   gaps.add(toAddr(parts[0].replace("\"","")),toAddr(parts[1].replace("\"","")));
  }
  Address cs=toAddr("11f3:0000"),ds=toAddr("0f98:0000");
  try(PrintWriter refs=new PrintWriter(new File(out,"gap-references.csv"),StandardCharsets.UTF_8);
      PrintWriter scalars=new PrintWriter(new File(out,"scalar-candidates.csv"),StandardCharsets.UTF_8);
      PrintWriter calls=new PrintWriter(new File(out,"callgraph.csv"),StandardCharsets.UTF_8)) {
   refs.println("source,target,type,instruction");scalars.println("source,candidate_target,assumed_segment,instruction");calls.println("caller,callee");
   InstructionIterator it=currentProgram.getListing().getInstructions(true);
   while(it.hasNext()) {
    Instruction ins=it.next();
    for(Reference ref:ins.getReferencesFrom())if(gaps.contains(ref.getToAddress()))refs.println(q(ins.getAddress().toString())+","+q(ref.getToAddress().toString())+","+q(ref.getReferenceType().toString())+","+q(ins.toString()));
    for(int i=0;i<ins.getNumOperands();i++)for(Object obj:ins.getOpObjects(i))if(obj instanceof Scalar) {
     long value=((Scalar)obj).getUnsignedValue();if(value>65535)continue;
     for(int n=0;n<2;n++) {Address target=(n==0?cs:ds).add(value);if(gaps.contains(target))scalars.println(q(ins.getAddress().toString())+","+q(target.toString())+","+q(n==0?"CS":"DS")+","+q(ins.toString()));}
    }
   }
   FunctionIterator functions=currentProgram.getFunctionManager().getFunctions(true);
   while(functions.hasNext()){Function f=functions.next();for(Function callee:f.getCalledFunctions(monitor))calls.println(q(f.getEntryPoint().toString())+","+q(callee.getEntryPoint().toString()));}
  }
 }
}
