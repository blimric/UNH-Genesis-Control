import java.nio.file.Files;
import java.nio.file.Path;
import org.csstudio.display.builder.model.persist.ModelReader;

/** Validate with the installed Phoebus model reader, without starting a GUI or PVs. */
public class ValidateModels {
    public static void main(String[] files) throws Exception {
        if (files.length == 0) throw new IllegalArgumentException("Supply one or more .bob files");
        int total = 0;
        for (String file : files) {
            try (var input = Files.newInputStream(Path.of(file))) {
                var reader = new ModelReader(input, file);
                reader.readModel();
                int errors = reader.getNumberOfWidgetErrors();
                total += errors;
                System.out.println(file + ": " + errors + " widget errors");
            }
        }
        if (total > 0) System.exit(1);
    }
}
