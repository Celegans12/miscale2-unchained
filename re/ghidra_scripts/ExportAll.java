// Post-script: dump decompiled C for every function, plus strings with xrefs.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.data.*;
import ghidra.program.model.symbol.*;
import java.io.*;
public class ExportAll extends GhidraScript {
    public void run() throws Exception {
        String out = getScriptArgs()[0];
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        try (PrintWriter pw = new PrintWriter(new FileWriter(out + "/decomp.c"))) {
            int n = 0;
            for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
                DecompileResults r = di.decompileFunction(f, 60, monitor);
                pw.println("// ==== " + f.getName() + " @ " + f.getEntryPoint() + " size " + f.getBody().getNumAddresses());
                pw.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "// decompile failed: " + r.getErrorMessage());
                n++;
            }
            println("functions: " + n);
        }
        try (PrintWriter pw = new PrintWriter(new FileWriter(out + "/strings.txt"))) {
            for (Data d : currentProgram.getListing().getDefinedData(true)) { if (!d.hasStringValue()) continue;
                StringBuilder xs = new StringBuilder();
                for (Reference ref : getReferencesTo(d.getAddress())) {
                    Function f = getFunctionContaining(ref.getFromAddress());
                    xs.append(" ").append(f == null ? ref.getFromAddress().toString() : f.getName());
                }
                pw.println(d.getAddress() + "\t" + d.getDefaultValueRepresentation() + "\t<-" + xs);
            }
        }
    }
}
