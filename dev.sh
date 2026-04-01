#!/bin/bash

# ARAP Development Helper Script

set -e

case "$1" in
  start)
    echo "Starting ARAP services..."
    docker compose up --build
    ;;
  
  stop)
    echo "Stopping ARAP services..."
    docker compose down
    ;;
  
  restart)
    echo "Restarting ARAP services..."
    docker compose down
    docker compose up --build
    ;;
  
  logs)
    if [ -z "$2" ]; then
      docker compose logs -f
    else
      docker compose logs -f "$2"
    fi
    ;;
  
  clean)
    echo "Cleaning up containers, volumes, and workspaces..."
    docker compose down -v
    rm -rf workspaces/*
    echo "Cleanup complete"
    ;;
  
  backend)
    echo "Starting backend only..."
    docker compose up backend
    ;;
  
  frontend)
    echo "Starting frontend only..."
    docker compose up frontend
    ;;
  
  worker)
    echo "Starting worker only..."
    docker compose up worker
    ;;
  
  health)
    echo "Checking backend health..."
    curl -s http://localhost:8000/api/health | jq .
    ;;
  
  *)
    echo "ARAP Development Helper"
    echo ""
    echo "Usage: ./dev.sh [command]"
    echo ""
    echo "Commands:"
    echo "  start       Start all services"
    echo "  stop        Stop all services"
    echo "  restart     Restart all services"
    echo "  logs [svc]  View logs (optionally for specific service)"
    echo "  clean       Clean up containers, volumes, and workspaces"
    echo "  backend     Start backend only"
    echo "  frontend    Start frontend only"
    echo "  worker      Start worker only"
    echo "  health      Check backend health"
    echo ""
    echo "Examples:"
    echo "  ./dev.sh start"
    echo "  ./dev.sh logs backend"
    echo "  ./dev.sh clean"
    ;;
esac
