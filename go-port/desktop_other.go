//go:build !windows

package main

import (
	"fmt"
	"os"
	"os/exec"
	"os/signal"
)

func configureCommand(c *exec.Cmd) {}
func showError(s string)           { fmt.Fprintln(os.Stderr, s) }
func platformUI(a *App) {
	fmt.Println(baseURL)
	c := make(chan os.Signal, 1)
	signal.Notify(c, os.Interrupt)
	<-c
	signal.Stop(c)
}

func requestExit(){}
