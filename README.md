# Pettopia Docker Optimisation

I compared two Dockerfiles for the Spring Boot backend of [Pettopia Online Pet Store](https://github.com/dtabs17/Pettopia-Online-Pet-Store) to see how much smaller the final image could be and how the change affected build time.

The experiment compared a single-stage Docker image against a multi-stage build that uses a Java Development Kit (JDK) to compile the application and a Java Runtime Environment (JRE) to run the packaged JAR.

## Results

| Metric | Single-stage baseline | Multi-stage build | Observed change |
| --- | ---: | ---: | ---: |
| Docker image disk usage | 917 MB | 557 MB | **39.3% smaller** |
| Docker-reported content size | 309 MB | 163 MB | **47.2% smaller** |
| Mean no-cache build time (5 runs each) | 99.872 s | 68.379 s | **31.5% lower** |

Image size was the primary measure. I ran five no-cache builds per configuration in two consecutive batches on the same laptop. The multi-stage builds were faster in those runs, but the experiment did not isolate the effect of the Dockerfile from factors such as Maven downloads, network conditions and system load.

## The problem

The baseline Dockerfile used a Java 25 JDK image to compile the Spring Boot application and also retained that same environment in the finished runtime image. Image inspection showed unnecessary build-time content remaining alongside the executable JAR, including:

- The full JDK environment, rather than a runtime-only Java image.
- The local Maven repository (`/root/.m2`), approximately 115 MB.
- Source files (`/app/src`), approximately 5.5 MB.
- Build output (`/app/target`), approximately 73 MB, including the required JAR.

These are different filesystem and layer measurements, so they should not be added together to calculate image size.

## The change

The multi-stage Dockerfile separates compilation from runtime packaging:

1. **Build stage:** Uses `eclipse-temurin:25-jdk-jammy` and the Maven wrapper to package the Spring Boot application.
2. **Runtime stage:** Starts from `eclipse-temurin:25-jre-jammy` and copies only the executable JAR from the build stage.

The application source and Maven packaging command were kept the same for both configurations. The improvement combined two changes, a separate runtime stage and a JRE-based final image. Their individual contributions were not measured separately.

The optimised image was checked for a working Java executable (OpenJDK 25.0.5) and the packaged application JAR (approximately 63 MB).

## Method

The comparison followed a practical **Define, Measure, Analyse, Improve, Control (DMAIC)** structure:

- **Define:** Set image size as the primary measure and full Docker build time as a secondary measure.
- **Measure:** Recorded image-size readings, inspected Docker layers and directories, and collected five no-cache elapsed times for each Dockerfile.
- **Analyse:** Compared descriptive statistics, visualised possible causes and assessed the difference between the two sets of build times. Used a fishbone diagram, cause-and-effect matrix, Pareto chart, FMEA and statistical checks.
- **Improve:** Selected and implemented a two-stage JDK/JRE Dockerfile without changing application features.
- **Control:** Proposed checks for later image-size regressions and build-time changes. I did not track those checks over time.

### Recorded build times

| Run | Baseline (s) | Multi-stage (s) |
| ---: | ---: | ---: |
| 1 | 104.023 | 72.084 |
| 2 | 102.713 | 70.806 |
| 3 | 98.173 | 78.337 |
| 4 | 96.614 | 61.424 |
| 5 | 97.835 | 59.246 |

The [measurement notes](evidence/README.md) explain why two pilot runs and one additional build were excluded.

### Reproduce the statistical analysis

The [verification script](analysis/verify_results.py) calculates the descriptive statistics, Shapiro-Wilk checks, Welch's independent-samples t-test, 95% confidence interval and exact two-sided Mann-Whitney U test directly from the [recorded measurements](evidence/build-times.csv). I added the script after the experiment so readers could check the published results directly from the CSV.

With Python 3.12-3.15 installed, run the following from the repository root (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r analysis/requirements.txt
.\.venv\Scripts\python.exe analysis/verify_results.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Each run number identifies a position within its own batch, so the script treats the two batches as independent samples. GitHub Actions runs the analysis and four unit tests on pull requests targeting `main` and on pushes to `main`.

## Tools and technologies

**Java 25, Spring Boot, Maven Wrapper, Docker, Docker Desktop, Docker BuildKit, WSL2/Ubuntu, Bash, PowerShell, Windows 11, Excel, diagrams.net (draw.io), Python and SciPy.**

Docker and shell tools were used for building, timing and image inspection. Excel, diagrams.net, Python and SciPy supported the investigation and analysis.

## Scope and limitations

The measurements came from a November 2026 working copy of the Pettopia backend. Repeating the original builds requires that historical source. This repository provides the Dockerfiles and recorded measurements, and the original source and build logs are unavailable here.

I verified that Java ran and the application JAR was present in the optimised image. A separate application startup attempt stopped when the MySQL connection was refused. Maven tests were skipped during packaging in both configurations. The experiment did not measure long-term build consistency or CI/CD performance.

## Documentation and evidence

The full [technical report](docs/technical-report.pdf) covers the investigation, experimental methodology, Dockerfile changes, benchmark results, statistical analysis, diagrams and proposed control checks.

The original configurations are available as separate files:

- [Baseline Dockerfile](docker/Dockerfile.baseline)
- [Optimised Dockerfile](docker/Dockerfile.optimised)

The recorded measurements and methodology are also available:

- [Raw benchmark data](evidence/build-times.csv)
- [Benchmark methodology](evidence/README.md)

## Author

[David Adebanwo](https://github.com/dtabs17)
