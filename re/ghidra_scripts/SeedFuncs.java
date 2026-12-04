// Create functions at every in-image code pointer (Thumb if odd, ARM if it hits a push).
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.lang.*;
import java.math.BigInteger;
public class SeedFuncs extends GhidraScript {
    public void run() throws Exception {
        Memory m = currentProgram.getMemory();
        long lo = 0x19010, hi = 0x19010 + 28416;
        Register tm = currentProgram.getRegister("TMode");
        int n = 0;
        for (long a = lo; a < hi - 3; a += 4) {
            long w = m.getInt(toAddr(a)) & 0xffffffffL;
            if (w <= lo || w >= hi) continue;
            boolean thumb = (w & 1) == 1;
            Address t = toAddr(w & ~1L);
            if (getFunctionAt(t) != null) continue;
            if (!thumb) {
                int ins = m.getInt(t);
                if ((ins & 0xffff0000) != 0xe92d0000) continue;
            } else {
                short h = m.getShort(t);
                if ((h & 0xfe00) != 0xb400) continue; // push {..}
            }
            try {
                clearListing(t, t.add(thumb ? 1 : 3));
                currentProgram.getProgramContext().setValue(tm, t, t.add(thumb ? 1 : 3), BigInteger.valueOf(thumb ? 1 : 0));
                disassemble(t);
                if (createFunction(t, null) != null) n++;
            } catch (Exception e) { println("skip " + t + " " + e.getMessage()); }
        }
        println("seeded " + n);
    }
}
