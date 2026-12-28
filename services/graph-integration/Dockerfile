FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS base
WORKDIR /app
EXPOSE 8006

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY src/FinSight.GraphIntegration/FinSight.GraphIntegration.csproj ./src/FinSight.GraphIntegration/
RUN dotnet restore ./src/FinSight.GraphIntegration/FinSight.GraphIntegration.csproj

COPY src/FinSight.GraphIntegration/ ./src/FinSight.GraphIntegration/
RUN dotnet build ./src/FinSight.GraphIntegration/FinSight.GraphIntegration.csproj -c Release -o /app/build

FROM build AS publish
RUN dotnet publish ./src/FinSight.GraphIntegration/FinSight.GraphIntegration.csproj -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "FinSight.GraphIntegration.dll"]
